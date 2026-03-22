"""Training utilities for the Neuroformer model.

Provides an improved training loop with proper train/val split,
early stopping, and scaler fitted on training data only (fixing
the data leakage in the legacy code).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_class_weight
from sklearn.metrics import classification_report, confusion_matrix

from sankalp.ml.neuroformer import NeuroformerV2
from sankalp.ml.artifacts import ModelArtifacts, save_artifacts


@dataclass
class TrainConfig:
    """Training configuration."""

    features_path: str = ""
    label_column: str = "diagnosis_label"
    num_epochs: int = 30
    batch_size: int = 16
    lr: float = 1e-3
    weight_decay: float = 1e-4
    test_size: float = 0.2
    random_state: int = 42
    d_model: int = 128
    n_heads: int = 4
    n_layers: int = 2
    dropout: float = 0.2
    patience: int = 10


@dataclass
class TrainResult:
    """Training result summary."""

    best_val_acc: float = 0.0
    final_test_acc: float = 0.0
    metrics: dict[str, Any] = field(default_factory=dict)
    artifacts_dir: str = ""


class EarlyStopper:
    """Early stopping to halt training when val loss stops improving."""

    def __init__(self, patience: int = 10, min_delta: float = 0.001) -> None:
        self.patience = patience
        self.min_delta = min_delta
        self.counter = 0
        self.best_loss: float | None = None

    def should_stop(self, val_loss: float) -> bool:
        """Return True if training should be stopped."""
        if self.best_loss is None:
            self.best_loss = val_loss
            return False

        if val_loss < self.best_loss - self.min_delta:
            self.best_loss = val_loss
            self.counter = 0
            return False

        self.counter += 1
        return self.counter >= self.patience


def train_neuroformer(
    config: TrainConfig,
    output_dir: Path | None = None,
) -> TrainResult:
    """Train NeuroformerV2 with proper data handling.

    Key improvements over legacy ``train_model_from_features``:
    - Scaler fitted on training data only (no data leakage)
    - Early stopping
    - Uses NeuroformerV2 with GELU and AdaptiveAvgPool
    - Saves structured artifacts

    Args:
        config: Training configuration.
        output_dir: Directory to save artifacts. If None, uses
            ``artifacts/`` in the project root.

    Returns:
        Training result summary.
    """
    if output_dir is None:
        output_dir = Path("artifacts")
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load data
    df = pd.read_excel(config.features_path)
    if config.label_column not in df.columns:
        raise ValueError(
            f"Label column '{config.label_column}' not found in data"
        )

    # Encode labels
    y_raw = df[config.label_column]
    if y_raw.dtype == object or str(y_raw.dtype).startswith("category"):
        codes, uniques = pd.factorize(y_raw)
        label_mapping = {int(i): str(cls) for i, cls in enumerate(uniques)}
        y_codes = codes
    else:
        y_codes = y_raw.astype(int).values
        unique_labels = np.unique(y_codes)
        label_mapping = {int(i): str(i) for i in unique_labels}

    # Extract numeric features
    X_df = df.select_dtypes(include=[np.number]).copy()
    if config.label_column in X_df.columns:
        X_df = X_df.drop(columns=[config.label_column])
    feature_columns = list(X_df.columns)

    # 2. Train/val split FIRST, then fit scaler on train only
    X_train_raw, X_val_raw, y_train_np, y_val_np = train_test_split(
        X_df.values, y_codes,
        test_size=config.test_size,
        random_state=config.random_state,
        stratify=y_codes,
    )

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train_raw)  # fit on train ONLY
    X_val_scaled = scaler.transform(X_val_raw)

    X_train = torch.tensor(X_train_scaled, dtype=torch.float32)
    X_val = torch.tensor(X_val_scaled, dtype=torch.float32)
    y_train = torch.tensor(y_train_np, dtype=torch.long)
    y_val = torch.tensor(y_val_np, dtype=torch.long)

    train_loader = DataLoader(
        TensorDataset(X_train, y_train),
        batch_size=config.batch_size,
        shuffle=True,
    )
    val_loader = DataLoader(
        TensorDataset(X_val, y_val),
        batch_size=config.batch_size,
        shuffle=False,
    )

    # 3. Model setup
    num_classes = len(np.unique(y_codes))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = NeuroformerV2(
        input_dim=X_train_scaled.shape[1],
        d_model=config.d_model,
        n_heads=config.n_heads,
        n_layers=config.n_layers,
        dropout=config.dropout,
        n_classes=num_classes,
    ).to(device)

    # Class imbalance handling
    class_weights_np = compute_class_weight(
        class_weight="balanced",
        classes=np.unique(y_train_np),
        y=y_train_np,
    )
    class_weights = torch.tensor(class_weights_np, dtype=torch.float32, device=device)

    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = optim.AdamW(
        model.parameters(), lr=config.lr, weight_decay=config.weight_decay
    )
    scheduler = optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=config.num_epochs
    )
    early_stopper = EarlyStopper(patience=config.patience)

    # 4. Training loop
    best_val_acc = 0.0
    best_state = model.state_dict()

    for epoch in range(config.num_epochs):
        # Train
        model.train()
        total_loss = 0.0
        for inputs, labels in train_loader:
            inputs, labels = inputs.to(device), labels.to(device)
            optimizer.zero_grad()
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()
            total_loss += loss.item()

        # Validate
        model.eval()
        correct, total = 0, 0
        val_loss = 0.0
        all_labels, all_preds = [], []
        with torch.no_grad():
            for inputs, labels in val_loader:
                inputs, labels = inputs.to(device), labels.to(device)
                outputs = model(inputs)
                val_loss += criterion(outputs, labels).item()
                _, predicted = torch.max(outputs, 1)
                total += labels.size(0)
                correct += (predicted == labels).sum().item()
                all_labels.append(labels.cpu())
                all_preds.append(predicted.cpu())

        val_acc = correct / total if total > 0 else 0.0
        scheduler.step()

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            best_state = model.state_dict().copy()

        print(
            f"Epoch [{epoch + 1}/{config.num_epochs}] | "
            f"Loss: {total_loss:.4f} | Val Acc: {val_acc:.4f}"
        )

        if early_stopper.should_stop(val_loss):
            print(f"Early stopping at epoch {epoch + 1}")
            break

    # 5. Final evaluation
    model.load_state_dict(best_state)

    y_true = torch.cat(all_labels).numpy()
    y_pred = torch.cat(all_preds).numpy()

    target_names = [
        label_mapping.get(int(i), str(i))
        for i in sorted(np.unique(y_true))
    ]
    print("\nValidation Report:")
    print(classification_report(y_true, y_pred, target_names=target_names, zero_division=0))
    print("Confusion Matrix:")
    print(confusion_matrix(y_true, y_pred))

    # 6. Save artifacts
    artifacts = ModelArtifacts(
        model_state=best_state,
        scaler=scaler,
        feature_columns=feature_columns,
        label_mapping=label_mapping,
        input_dim=X_train_scaled.shape[1],
        n_classes=num_classes,
        config={
            "features_path": config.features_path,
            "label_column": config.label_column,
            "num_epochs": config.num_epochs,
            "batch_size": config.batch_size,
            "lr": config.lr,
            "d_model": config.d_model,
            "n_heads": config.n_heads,
            "n_layers": config.n_layers,
        },
        metrics={
            "best_val_acc": best_val_acc,
        },
    )
    save_artifacts(artifacts, output_dir)

    return TrainResult(
        best_val_acc=best_val_acc,
        metrics={"best_val_acc": best_val_acc},
        artifacts_dir=str(output_dir),
    )
