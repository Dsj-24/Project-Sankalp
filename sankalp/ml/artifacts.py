"""Model artifact management — save and load versioned bundles."""

from __future__ import annotations

import json
import pickle
from dataclasses import dataclass, asdict, field
from datetime import datetime
from pathlib import Path
from typing import Any

import torch

try:
    from sklearn.preprocessing import StandardScaler
except ImportError:
    StandardScaler = None  # type: ignore[assignment,misc]


@dataclass
class ModelArtifacts:
    """Everything needed to reproduce inference."""

    model_state: dict[str, Any]
    scaler: Any  # StandardScaler
    feature_columns: list[str]
    label_mapping: dict[int, str]
    input_dim: int
    n_classes: int
    config: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    version: str = "0.1.0"
    created_at: str = field(
        default_factory=lambda: datetime.now().isoformat(timespec="seconds")
    )


def save_artifacts(artifacts: ModelArtifacts, directory: Path) -> None:
    """Save all artifacts as a versioned bundle to *directory*."""
    directory.mkdir(parents=True, exist_ok=True)

    torch.save(artifacts.model_state, directory / "model.pth")

    with open(directory / "scaler.pkl", "wb") as f:
        pickle.dump(artifacts.scaler, f)

    meta = {
        "input_dim": artifacts.input_dim,
        "n_classes": artifacts.n_classes,
        "feature_columns": artifacts.feature_columns,
        "label_mapping": artifacts.label_mapping,
        "config": artifacts.config,
        "metrics": artifacts.metrics,
        "version": artifacts.version,
        "created_at": artifacts.created_at,
    }
    with open(directory / "meta.json", "w") as f:
        json.dump(meta, f, indent=2)

    # Also save meta as pkl for backward compat with train_neuroformer.py
    pkl_meta = {
        "input_dim": artifacts.input_dim,
        "label_column": artifacts.config.get("label_column", "diagnosis_label"),
        "label_mapping": {
            int(k): v for k, v in artifacts.label_mapping.items()
        },
        "feature_columns": artifacts.feature_columns,
    }
    with open(directory / "meta.pkl", "wb") as f:
        pickle.dump(pkl_meta, f)


def load_artifacts(directory: Path) -> ModelArtifacts:
    """Load a previously saved artifact bundle from *directory*."""
    meta_json_path = directory / "meta.json"
    meta_pkl_path = directory / "meta.pkl"

    if meta_json_path.exists():
        with open(meta_json_path) as f:
            meta = json.load(f)
    elif meta_pkl_path.exists():
        with open(meta_pkl_path, "rb") as f:
            meta = pickle.load(f)
    else:
        raise FileNotFoundError(
            f"No meta.json or meta.pkl found in {directory}"
        )

    model_state = torch.load(
        directory / "model.pth",
        map_location="cpu",
        weights_only=True,
    )

    with open(directory / "scaler.pkl", "rb") as f:
        scaler = pickle.load(f)

    label_mapping = meta.get("label_mapping", {})
    if isinstance(label_mapping, dict):
        label_mapping = {int(k): str(v) for k, v in label_mapping.items()}

    return ModelArtifacts(
        model_state=model_state,
        scaler=scaler,
        feature_columns=meta.get("feature_columns", []),
        label_mapping=label_mapping,
        input_dim=int(meta.get("input_dim", 0)),
        n_classes=int(meta.get("n_classes", len(label_mapping) or 2)),
        config=meta.get("config", {}),
        metrics=meta.get("metrics", {}),
        version=meta.get("version", "unknown"),
        created_at=meta.get("created_at", ""),
    )
