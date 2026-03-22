"""Inference engine — load model and predict ADHD risk scores."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch

from sankalp.ml.neuroformer import NeuroformerV2
from sankalp.ml.artifacts import ModelArtifacts, load_artifacts


class InferenceEngine:
    """Wraps a trained NeuroformerV2 for inference.

    Usage::

        engine = InferenceEngine.from_directory(Path("artifacts/"))
        probs = engine.predict_proba(features_df)
        risk_score = probs[:, engine.adhd_index]
    """

    def __init__(
        self,
        model: NeuroformerV2,
        scaler: Any,
        feature_columns: list[str],
        label_mapping: dict[int, str],
        device: torch.device,
    ) -> None:
        self.model = model
        self.scaler = scaler
        self.feature_columns = feature_columns
        self.label_mapping = label_mapping
        self.device = device

        # Find the ADHD class index
        self.adhd_index = self._find_adhd_index()

    def _find_adhd_index(self) -> int:
        """Identify which class index corresponds to ADHD."""
        for idx, name in self.label_mapping.items():
            if "adhd" in str(name).lower() and "non" not in str(name).lower():
                return int(idx)
        return 1  # Default fallback

    @classmethod
    def from_directory(cls, directory: Path) -> "InferenceEngine":
        """Load a trained model from an artifacts directory."""
        artifacts = load_artifacts(directory)
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        model = NeuroformerV2(
            input_dim=artifacts.input_dim,
            n_classes=artifacts.n_classes,
        )
        model.load_state_dict(artifacts.model_state)
        model.to(device).eval()

        return cls(
            model=model,
            scaler=artifacts.scaler,
            feature_columns=artifacts.feature_columns,
            label_mapping=artifacts.label_mapping,
            device=device,
        )

    @classmethod
    def from_artifacts(cls, artifacts: ModelArtifacts) -> "InferenceEngine":
        """Create engine from a ModelArtifacts instance."""
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        model = NeuroformerV2(
            input_dim=artifacts.input_dim,
            n_classes=artifacts.n_classes,
        )
        model.load_state_dict(artifacts.model_state)
        model.to(device).eval()

        return cls(
            model=model,
            scaler=artifacts.scaler,
            feature_columns=artifacts.feature_columns,
            label_mapping=artifacts.label_mapping,
            device=device,
        )

    def predict_proba(self, X_df: pd.DataFrame) -> np.ndarray:
        """Run inference and return class probabilities.

        Args:
            X_df: DataFrame containing the feature columns.

        Returns:
            Array of shape ``(n_samples, n_classes)`` with softmax
            probabilities.
        """
        X_feat = X_df[self.feature_columns].copy()
        X_scaled = self.scaler.transform(X_feat.values)
        X_tensor = torch.tensor(X_scaled, dtype=torch.float32, device=self.device)

        with torch.no_grad():
            logits = self.model(X_tensor)
            probs = torch.softmax(logits, dim=1).cpu().numpy()

        return probs

    def predict_risk_score(self, X_df: pd.DataFrame) -> np.ndarray:
        """Return the ADHD probability (π(s)) for each sample."""
        probs = self.predict_proba(X_df)
        return probs[:, self.adhd_index]
