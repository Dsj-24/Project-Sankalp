"""Tests for Pydantic schemas."""

import pytest
from pydantic import ValidationError

from sankalp.api.schemas import (
    GameEvent,
    GameType,
    RiskPrediction,
    RiskTier,
    SessionCreate,
    SessionFeatures,
    HealthResponse,
    EventBatch,
)


class TestGameType:
    def test_valid_values(self):
        assert GameType.SPACE_RANGER == "space_ranger"
        assert GameType.WHACK_A_RAT == "whack_a_rat"
        assert GameType.TREASURE_TRAIL == "treasure_trail"
        assert GameType.BUZZ_WIRE == "buzz_wire"


class TestRiskTier:
    def test_valid_values(self):
        assert RiskTier.LOW == "low"
        assert RiskTier.MEDIUM == "medium"
        assert RiskTier.HIGH == "high"


class TestSessionCreate:
    def test_valid_session(self):
        s = SessionCreate(player_id="p1", age=10)
        assert s.player_id == "p1"
        assert s.age == 10
        assert s.gender == "Prefer not to say"

    def test_age_too_low(self):
        with pytest.raises(ValidationError):
            SessionCreate(player_id="p1", age=2)

    def test_age_too_high(self):
        with pytest.raises(ValidationError):
            SessionCreate(player_id="p1", age=101)


class TestGameEvent:
    def test_valid_event(self):
        e = GameEvent(
            timestamp_ms=1234567890,
            event_type="hit_alien",
            game_type=GameType.SPACE_RANGER,
        )
        assert e.event_value == {}

    def test_event_with_value(self):
        e = GameEvent(
            timestamp_ms=1234567890,
            event_type="fire",
            event_value={"x": 50},
            game_type=GameType.SPACE_RANGER,
        )
        assert e.event_value["x"] == 50


class TestRiskPrediction:
    def test_valid_prediction(self):
        p = RiskPrediction(
            session_id="s1",
            risk_score=0.73,
            risk_tier=RiskTier.HIGH,
            threshold_used=0.5,
        )
        assert p.risk_score == 0.73
        assert "screening tool" in p.disclaimer.lower()

    def test_risk_score_bounds(self):
        with pytest.raises(ValidationError):
            RiskPrediction(
                session_id="s1",
                risk_score=1.5,
                risk_tier=RiskTier.HIGH,
                threshold_used=0.5,
            )

        with pytest.raises(ValidationError):
            RiskPrediction(
                session_id="s1",
                risk_score=-0.1,
                risk_tier=RiskTier.LOW,
                threshold_used=0.5,
            )


class TestEventBatch:
    def test_valid_batch(self):
        batch = EventBatch(events=[
            GameEvent(
                timestamp_ms=1000,
                event_type="fire",
                game_type=GameType.SPACE_RANGER,
            ),
            GameEvent(
                timestamp_ms=2000,
                event_type="hit_alien",
                game_type=GameType.SPACE_RANGER,
            ),
        ])
        assert len(batch.events) == 2


class TestHealthResponse:
    def test_health(self):
        h = HealthResponse(version="0.1.0", model_loaded=True)
        assert h.status == "ok"
