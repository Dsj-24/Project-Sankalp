"""
NeuroformerV2 Sequence Training Pipeline (T > 1)
Demonstrates true sequence modeling by chunking sessions into time windows.

The input tensor shape changes from:
    (BatchSize, Features)  -> MLP Baseline (T=1)
To:
    (BatchSize, TimeWindows, Features) -> True Transformer (T>1)
"""

import os
import argparse
from pathlib import Path
import pickle
import numpy as np
import pandas as pd

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, f1_score
import mlflow

from sankalp.config import get_settings
from sankalp.ml.neuroformer import NeuroformerV2
from scripts.train_neuroformer_v2 import FocalLoss


def simulate_sequence_data(num_sessions=200, max_windows=6, num_features=9):
    """
    Simulates sequence data based on the paper's 'Future Work' section.
    Instead of 1 aggregated row per session, we aggregate features every 5-30 seconds,
    resulting in up to `max_windows` rows per session.
    """
    print("Generating simulated sequence data (T>1)...")
    data = []
    
    # Simulate basic ADHD indicators
    for i in range(num_sessions):
        is_adhd = np.random.rand() > 0.5
        label = 1 if is_adhd else 0
        
        # Real sessions might end early, so length varies
        seq_len = np.random.randint(3, max_windows + 1)
        
        # Base cognitive profile
        base_reaction = 400 if is_adhd else 300
        
        for t in range(seq_len):
            # ADHD pattern: performance degrades severely over time (t)
            fatigue_factor = (t * 20) if is_adhd else (t * 5)
            
            row = {
                "session_id": f"sess_{i}",
                "window_idx": t,
                "rt_mean_ms": base_reaction + fatigue_factor + np.random.randn() * 20,
                "attention_score": max(0, 100 - fatigue_factor - np.random.randn() * 10),
                "diagnosis_label": label
            }
            # Add dummy features to reach num_features
            for f in range(2, num_features):
                row[f'feat_{f}'] = np.random.randn()
                
            data.append(row)
            
    return pd.DataFrame(data)


def preprocess_sequence_data(df, max_len=6, label_col="diagnosis_label"):
    """
    Groups tabular data by session_id and pads sequences to shape:
    (Num_Sessions, Max_Windows, Num_Features)
    """
    features_cols = [c for c in df.columns if c not in ['session_id', 'window_idx', 'diagnosis_label']]
    
    sessions = df.groupby('session_id')
    
    X_seq = []
    y = []
    
    for session_id, group in sessions:
        group = group.sort_values('window_idx')
        label = group[label_col].iloc[0]
        
        # Extract feature matrix for this session: shape (T, F)
        feat_matrix = group[features_cols].values
        T, F = feat_matrix.shape
        
        # Pad sequence to max_len with zeros
        padded = np.zeros((max_len, F))
        actual_len = min(T, max_len)
        padded[:actual_len, :] = feat_matrix[:actual_len, :]
        
        # Create an attention mask: True means "ignore this padded timestep"
        mask = np.ones(max_len, dtype=bool)
        mask[:actual_len] = False
        
        X_seq.append(padded)
        y.append(label)
        
    return np.array(X_seq), np.array(y), features_cols


def train_sequence():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=1e-3)
    args = parser.parse_args()
    
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    
    # 1. Load Data
    df = simulate_sequence_data()
    X_3d, y, feature_columns = preprocess_sequence_data(df, max_len=6)
    
    # X_3d shape: (BathSize/NumSessions, TimeSteps=6, Features=8)
    print(f"Sequence Tensor Shape: {X_3d.shape}  -> (Batch, T, Features)")
    
    # 2. Stratified Split
    X_train, X_temp, y_train, y_temp = train_test_split(X_3d, y, test_size=0.3, random_state=42, stratify=y)
    X_val, X_test, y_val, y_test = train_test_split(X_temp, y_temp, test_size=0.5, random_state=42, stratify=y_temp)
    
    # 3. 3D Scaling (Fit on Train ONLY)
    # We must reshape to 2D to fit the scaler, then reshape back to 3D.
    N_tr, T, F = X_train.shape
    scaler = StandardScaler()
    
    # Fit on all non-zero padded timesteps in train set
    X_train_2d = X_train.reshape(-1, F)
    # Filter out pure zero rows (padding) before fitting scaler
    non_zero_mask = ~np.all(X_train_2d == 0, axis=1)
    scaler.fit(X_train_2d[non_zero_mask])
    
    # Transform all sets
    X_train = scaler.transform(X_train.reshape(-1, F)).reshape(N_tr, T, F)
    X_val = scaler.transform(X_val.reshape(-1, F)).reshape(X_val.shape[0], T, F)
    X_test = scaler.transform(X_test.reshape(-1, F)).reshape(X_test.shape[0], T, F)
    
    # 4. DataLoaders
    train_ds = TensorDataset(torch.FloatTensor(X_train), torch.LongTensor(y_train))
    val_ds = TensorDataset(torch.FloatTensor(X_val), torch.LongTensor(y_val))
    test_ds = TensorDataset(torch.FloatTensor(X_test), torch.LongTensor(y_test))
    
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False)
    
    # 5. Initialize True Transformer (max_seq_len=6)
    model = NeuroformerV2(input_dim=F, n_classes=2, max_seq_len=T).to(device)
    criterion = FocalLoss(gamma=2.0)
    optimizer = optim.AdamW(model.parameters(), lr=args.lr)
    
    # 6. MLflow Training Loop
    mlflow.set_tracking_uri("sqlite:///mlruns.db")
    mlflow.set_experiment("Sankalp-Neuroformer-T_GT_1")
    
    with mlflow.start_run():
        print("Training T>1 Sequence Transformer...")
        for epoch in range(args.epochs):
            model.train()
            train_loss = 0
            for batch_x, batch_y in train_loader:
                batch_x, batch_y = batch_x.to(device), batch_y.to(device)
                optimizer.zero_grad()
                
                # Forward pass: model knows x.dim() == 3, uses self-attention!
                logits = model(batch_x) 
                
                loss = criterion(logits, batch_y)
                loss.backward()
                optimizer.step()
                train_loss += loss.item()
                
            # Quick validation check
            model.eval()
            val_preds, val_y = [], []
            with torch.no_grad():
                for bx, by in val_loader:
                    logits = model(bx.to(device))
                    val_preds.extend(torch.argmax(logits, dim=1).cpu().numpy())
                    val_y.extend(by.numpy())
            
            val_acc = accuracy_score(val_y, val_preds)
            mlflow.log_metrics({"train_loss": train_loss/len(train_loader), "val_acc": val_acc}, step=epoch)
            
            if (epoch+1) % 10 == 0:
                print(f"Epoch {epoch+1:03d} | Train Loss: {train_loss/len(train_loader):.4f} | Val Acc: {val_acc:.2%}")
                
        print("[OK] Sequence Training Complete!")
        print("Run `mlflow ui --backend-store-uri sqlite:///mlruns.db` to view tracking dashboard.")

if __name__ == "__main__":
    train_sequence()
