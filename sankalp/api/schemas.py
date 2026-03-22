"""Pydantic schemas for the Sankalp API."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ─── Enums ───────────────────────────────────────────────────────────

class RiskTier(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class GameType(str, Enum):
    SPACE_RANGER = "space_ranger"
    WHACK_A_RAT = "whack_a_rat"
    BUZZ_WIRE = "buzz_wire"
    PATTERN_RECALL = "pattern_recall"


# ─── Request Schemas ─────────────────────────────────────────────────

class GameEvent(BaseModel):
    """A single in-game event."""
    timestamp_ms: int
    event_type: str
    event_value: dict[str, Any] = Field(default_factory=dict)
    game_type: GameType


class EventBatch(BaseModel):
    """Batch of game events to append to a session."""
    events: list[GameEvent]


class SessionCreate(BaseModel):
    """Create a new game session."""
    player_id: str
    age: int = Field(ge=3, le=100)
    gender: str = "Prefer not to say"
    handedness: str = "Right"
    difficulty: str = "Medium"
    diagnosis_label: str = "Unknown"
    medication: str = "Unknown"


class PredictionRequest(BaseModel):
    """Request body for inference endpoint."""
    session_id: str | None = None
    features: dict[str, float] | None = None


# ─── Response Schemas ────────────────────────────────────────────────

class SessionResponse(BaseModel):
    """Response after creating a session."""
    session_id: str
    player_id: str
    created_at: str


class SessionFeatures(BaseModel):
    """Aggregated features for a session."""
    session_id: str
    attention_final_score: float | None = None
    rockets_hit_final: int | None = None
    rt_mean_ms: float | None = None
    rt_std_ms: float | None = None
    rt_hit_rate: float | None = None
    memory_accuracy: float | None = None
    memory_rt_mean_ms: float | None = None


class RiskPrediction(BaseModel):
    """Risk prediction response."""
    session_id: str
    risk_score: float = Field(ge=0.0, le=1.0, description="π(s) from Neuroformer")
    risk_tier: RiskTier
    threshold_used: float
    model_version: str = "0.1.0"
    disclaimer: str = (
        "This is a screening tool for research purposes only. "
        "It does NOT provide a clinical diagnosis. "
        "Please consult a qualified healthcare professional for any concerns about ADHD."
    )


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = "ok"
    version: str
    model_loaded: bool
