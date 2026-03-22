"""
NeuroformerV2 Training Pipeline
Professional MLOps-style PyTorch training loop with MLflow integration.
"""

import os
import argparse
from pathlib import Path
import json
import pickle

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset
import pandas as pd
import numpy as np

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
import mlflow

from sankalp.config import get_settings
from sankalp.ml.neuroformer import NeuroformerV2


def generate_mock_data(num_samples: int = 200) -> pd.DataFrame:
    """Generate mock features if the database/Excel is empty."""
    print("⚠️  Training data not found. Generating mock dataset for demonstration...")
    np.random.seed(42)
    
    # 50/50 ADHD vs Non-ADHD
    labels = np.random.randint(0, 2, size=num_samples)
    
    # ADHD profiles tend to have higher reaction times and lower accuracy
    rt_mean = np.where(labels == 1, np.random.normal(450, 50, num_samples), np.random.normal(320, 40, num_samples))
    rt_std = np.where(labels == 1, np.random.normal(120, 30, num_samples), np.random.normal(60, 20, num_samples))
    rt_hit_rate = np.where(labels == 1, np.random.normal(0.65, 0.1, num_samples), np.random.normal(0.85, 0.08, num_samples))
    attention_score = np.where(labels == 1, np.random.normal(45, 10, num_samples), np.random.normal(80, 15, num_samples))
    
    # New features
    bw_time = np.where(labels == 1, np.random.normal(25000, 5000, num_samples), np.random.normal(18000, 3000, num_samples))
    bw_hits = np.where(labels == 1, np.random.normal(4, 2, num_samples), np.random.normal(1, 1, num_samples))
    pr_rt = np.where(labels == 1, np.random.normal(800, 200, num_samples), np.random.normal(500, 100, num_samples))
    pr_acc = np.where(labels == 1, np.random.normal(0.6, 0.15, num_samples), np.random.normal(0.9, 0.1, num_samples))
    pr_lvl = np.where(labels == 1, np.random.normal(3, 1, num_samples), np.random.normal(6, 1, num_samples))
    
    df = pd.DataFrame({
        "attention_final_score": np.clip(attention_score, 0, 100),
        "rt_mean_ms": rt_mean,
        "rt_std_ms": rt_std,
        "rt_hit_rate": np.clip(rt_hit_rate, 0, 1),
        "bw_time_ms": np.clip(bw_time, 5000, 60000),
        "bw_hits_final": np.clip(np.round(bw_hits), 0, 20),
        "pr_rt_mean_ms": pr_rt,
        "pr_accuracy": np.clip(pr_acc, 0, 1),
        "pr_level_final": np.clip(np.round(pr_lvl), 1, 10),
        "diagnosis_label": labels
    })
    return df

def get_data(filepath: str, label_column: str = "diagnosis_label"):
    """Load and preprocess feature data."""
    if not os.path.exists(filepath):
        df = generate_mock_data()
    else:
        df = pd.read_excel(filepath)
        
    if label_column not in df.columns:
        raise ValueError(f"Label column '{label_column}' not found.")
        
    y_raw = df[label_column]
    
    # Map labels (e.g., 'Non-ADHD' -> 0, 'ADHD' -> 1)
    if y_raw.dtype == object or str(y_raw.dtype).startswith("category"):
        codes, uniques = pd.factorize(y_raw)
        label_mapping = {int(i): str(cls) for i, cls in enumerate(uniques)}
        y = codes
    else:
        y = y_raw.astype(int).values
        label_mapping = {int(i): str(i) for i in np.unique(y)}
        
    # Drop non-numeric and label columns
    X_df = df.select_dtypes(include=[np.number]).copy()
    if label_column in X_df.columns:
        X_df = X_df.drop(columns=[label_column])
        
    # Identify ADHD class index for metrics
    adhd_idx = 1
    for k, v in label_mapping.items():
        if "adhd" in v.lower() and "non" not in v.lower():
            adhd_idx = k
            break
            
    return X_df, np.array(y), list(X_df.columns), label_mapping, adhd_idx


class FocalLoss(nn.Module):
    """Focal Loss to handle class imbalance."""
    def __init__(self, alpha=None, gamma=2):
        super(FocalLoss, self).__init__()
        self.alpha = alpha
        self.gamma = gamma
        self.ce = nn.CrossEntropyLoss(weight=self.alpha, reduction='none')

    def forward(self, inputs, targets):
        ce_loss = self.ce(inputs, targets)
        pt = torch.exp(-ce_loss)
        focal_loss = ((1 - pt) ** self.gamma * ce_loss).mean()
        return focal_loss


def train():
    parser = argparse.ArgumentParser(description="Train Neuroformer V2")
    parser.add_argument("--data", type=str, default="features_per_session.xlsx", help="Path to features Excel")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=1e-3)
    args = parser.parse_args()
    
    settings = get_settings()
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    
    print(f"Loading data from {args.data}...")
    X_df, y, feature_columns, label_mapping, adhd_idx = get_data(args.data)
    
    # 1. Stratified Split
    X_train, X_temp, y_train, y_temp = train_test_split(
        X_df.values, y, test_size=0.3, random_state=42, stratify=y
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp, test_size=0.5, random_state=42, stratify=y_temp
    )
    
    # 2. Fit Scaler ONLY on train to prevent data leakage
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_val_scaled = scaler.transform(X_val)
    X_test_scaled = scaler.transform(X_test)
    
    # 3. Create DataLoaders
    train_ds = TensorDataset(torch.FloatTensor(X_train_scaled), torch.LongTensor(y_train))
    val_ds = TensorDataset(torch.FloatTensor(X_val_scaled), torch.LongTensor(y_val))
    test_ds = TensorDataset(torch.FloatTensor(X_test_scaled), torch.LongTensor(y_test))
    
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False)
    test_loader = DataLoader(test_ds, batch_size=args.batch_size, shuffle=False)
    
    # 4. Model & Optimizers
    num_classes = len(label_mapping)
    model = NeuroformerV2(input_dim=len(feature_columns), n_classes=num_classes).to(device)
    
    # Calculate class weights for imbalance
    class_counts = np.bincount(y_train)
    weights = torch.FloatTensor(1. / class_counts).to(device)
    criterion = FocalLoss(alpha=weights, gamma=2.0)
    
    optimizer = optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=5)
    
    # 5. MLflow Tracking Loop
    mlflow.set_tracking_uri("sqlite:///mlruns.db")
    mlflow.set_experiment("Sankalp-Neuroformer-Training")
    
    with mlflow.start_run():
        mlflow.log_params({
            "epochs": args.epochs,
            "batch_size": args.batch_size,
            "learning_rate": args.lr,
            "input_dim": len(feature_columns),
            "num_classes": num_classes
        })
        
        best_val_loss = float('inf')
        best_model_state = None
        
        print("Starting training loop...")
        for epoch in range(args.epochs):
            # Train Phase
            model.train()
            train_loss = 0
            for batch_x, batch_y in train_loader:
                batch_x, batch_y = batch_x.to(device), batch_y.to(device)
                optimizer.zero_grad()
                logits = model(batch_x)
                loss = criterion(logits, batch_y)
                loss.backward()
                optimizer.step()
                train_loss += loss.item()
                
            train_loss /= len(train_loader)
            
            # Val Phase
            model.eval()
            val_loss = 0
            all_preds, all_labels = [], []
            with torch.no_grad():
                for batch_x, batch_y in val_loader:
                    batch_x, batch_y = batch_x.to(device), batch_y.to(device)
                    logits = model(batch_x)
                    loss = criterion(logits, batch_y)
                    val_loss += loss.item()
                    preds = torch.argmax(logits, dim=1)
                    all_preds.extend(preds.cpu().numpy())
                    all_labels.extend(batch_y.cpu().numpy())
            
            val_loss /= len(val_loader)
            scheduler.step(val_loss)
            
            val_acc = accuracy_score(all_labels, all_preds)
            val_f1 = f1_score(all_labels, all_preds, pos_label=adhd_idx, zero_division=0)
            
            mlflow.log_metrics({
                "train_loss": train_loss,
                "val_loss": val_loss,
                "val_accuracy": val_acc,
                "val_f1_adhd": val_f1
            }, step=epoch)
            
            if val_loss < best_val_loss:
                best_val_loss = val_loss
                best_model_state = model.state_dict()
                print(f"Epoch {epoch+1:03d}: New Best Val Loss! ({val_loss:.4f})  [Val Acc: {val_acc:.2%}]")
        
        # 6. Evaluation on Test Set
        print("\nEvaluating best model on Test set...")
        model.load_state_dict(best_model_state)
        model.eval()
        
        test_preds, test_labels = [], []
        with torch.no_grad():
            for batch_x, batch_y in test_loader:
                batch_x = batch_x.to(device)
                logits = model(batch_x)
                preds = torch.argmax(logits, dim=1)
                test_preds.extend(preds.cpu().numpy())
                test_labels.extend(batch_y.numpy())
                
        test_acc = accuracy_score(test_labels, test_preds)
        test_f1 = f1_score(test_labels, test_preds, pos_label=adhd_idx, zero_division=0)
        test_prec = precision_score(test_labels, test_preds, pos_label=adhd_idx, zero_division=0)
        test_rec = recall_score(test_labels, test_preds, pos_label=adhd_idx, zero_division=0)
        
        print("-" * 30)
        print(f"Test Accuracy:  {test_acc:.2%}")
        print(f"Test F1 (ADHD): {test_f1:.4f}")
        print(f"Test Precision: {test_prec:.4f}")
        print(f"Test Recall:    {test_rec:.4f}")
        print("-" * 30)
        
        mlflow.log_metrics({
            "test_accuracy": test_acc,
            "test_f1_adhd": test_f1,
            "test_precision_adhd": test_prec,
            "test_recall_adhd": test_rec
        })
        
        # 7. Save strictly coupled artifacts
        settings.artifacts_dir.mkdir(parents=True, exist_ok=True)
        
        torch.save(best_model_state, settings.model_path)
        with open(settings.scaler_path, "wb") as f:
            pickle.dump(scaler, f)
            
        meta = {
            "input_dim": len(feature_columns),
            "feature_columns": feature_columns,
            "label_mapping": label_mapping,
            "adhd_index": adhd_idx,
            "mlflow_run_id": mlflow.active_run().info.run_id,
            "test_metrics": {
                "accuracy": test_acc,
                "f1": test_f1
            }
        }
        with open(settings.meta_path, "wb") as f:
            pickle.dump(meta, f)
            
        print(f"\n[OK] Training complete. Artifacts saved to {settings.artifacts_dir}")
        print("Run `mlflow ui --backend-store-uri sqlite:///mlruns.db` to view tracking dashboard.")

if __name__ == "__main__":
    train()
