"""Risk tier classification logic.

Converts Neuroformer π(s) scores into actionable risk tiers.
"""

from __future__ import annotations

from enum import Enum
from typing import Sequence

import numpy as np


class RiskTier(str, Enum):
    """ADHD risk tier classification."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


def classify_risk(
    score: float,
    low_threshold: float = 0.33,
    high_threshold: float = 0.66,
) -> RiskTier:
    """Classify a single risk score into a tier.

    Args:
        score: π(s) ∈ [0, 1] from Neuroformer.
        low_threshold: Below this → Low risk.
        high_threshold: At or above this → High risk.

    Returns:
        The corresponding risk tier.
    """
    if score >= high_threshold:
        return RiskTier.HIGH
    elif score >= low_threshold:
        return RiskTier.MEDIUM
    else:
        return RiskTier.LOW


def classify_risk_batch(
    scores: np.ndarray | Sequence[float],
    low_threshold: float = 0.33,
    high_threshold: float = 0.66,
) -> list[RiskTier]:
    """Classify a batch of risk scores into tiers."""
    return [classify_risk(s, low_threshold, high_threshold) for s in scores]


DISCLAIMER = (
    "This is a screening tool for research purposes only. "
    "It does NOT provide a clinical diagnosis. "
    "Please consult a qualified healthcare professional for any concerns about ADHD."
)
