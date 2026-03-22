"""Tests for feature aggregation."""

import tempfile
from pathlib import Path

import pandas as pd
import pytest

from sankalp.core.features import aggregate_features


@pytest.fixture
def seed_dir(tmp_path: Path):
    """Create minimal seed data for testing."""
    sid = "test-session-001"

    # Attention data
    att = pd.DataFrame([
        {"session_id": sid, "player_id": "p1", "timestamp_ms": 1000,
         "event_type": "hit_alien", "score_total": 5, "rockets_hit_total": 1},
        {"session_id": sid, "player_id": "p1", "timestamp_ms": 2000,
         "event_type": "fire", "score_total": 7, "rockets_hit_total": 1},
    ])
    att.to_excel(tmp_path / "attention.xlsx", index=False)

    # Reaction time data
    rt = pd.DataFrame([
        {"session_id": sid, "player_id": "p1", "reaction_time_ms": 350,
         "whacked": True, "score_total": 1, "rats_missed_total": 0},
        {"session_id": sid, "player_id": "p1", "reaction_time_ms": 420,
         "whacked": True, "score_total": 2, "rats_missed_total": 0},
        {"session_id": sid, "player_id": "p1", "reaction_time_ms": None,
         "whacked": False, "score_total": 2, "rats_missed_total": 1},
    ])
    rt.to_excel(tmp_path / "reaction.xlsx", index=False)

    # Memory data
    mem = pd.DataFrame([
        {"session_id": sid, "player_id": "p1", "correct": True,
         "reaction_time_ms": 800, "score_total": 1},
        {"session_id": sid, "player_id": "p1", "correct": False,
         "reaction_time_ms": 1200, "score_total": 1},
    ])
    mem.to_excel(tmp_path / "memory.xlsx", index=False)

    # Metadata
    meta = pd.DataFrame([
        {"session_id": sid, "player_id": "p1", "age": 10, "gender": "Male",
         "diagnosis_label": "Non-ADHD"},
    ])
    meta.to_excel(tmp_path / "metadata.xlsx", index=False)

    return tmp_path


class TestAggregateFeatures:
    def test_basic_aggregation(self, seed_dir: Path):
        output = seed_dir / "features.xlsx"
        result = aggregate_features(
            attention_path=seed_dir / "attention.xlsx",
            reaction_path=seed_dir / "reaction.xlsx",
            memory_path=seed_dir / "memory.xlsx",
            session_metadata_path=seed_dir / "metadata.xlsx",
            output_path=output,
        )
        assert not result.empty
        assert "session_id" in result.columns
        assert len(result) == 1

    def test_expected_columns(self, seed_dir: Path):
        result = aggregate_features(
            attention_path=seed_dir / "attention.xlsx",
            reaction_path=seed_dir / "reaction.xlsx",
            memory_path=seed_dir / "memory.xlsx",
            session_metadata_path=seed_dir / "metadata.xlsx",
            output_path=seed_dir / "features.xlsx",
        )
        expected_cols = [
            "session_id", "attention_final_score", "rt_mean_ms",
            "memory_accuracy",
        ]
        for col in expected_cols:
            assert col in result.columns, f"Missing column: {col}"

    def test_empty_inputs(self, tmp_path: Path):
        """Empty Excel files should not crash."""
        # Create empty files with just headers
        for name in ["att.xlsx", "rt.xlsx", "mem.xlsx", "meta.xlsx"]:
            pd.DataFrame().to_excel(tmp_path / name, index=False)

        result = aggregate_features(
            attention_path=tmp_path / "att.xlsx",
            reaction_path=tmp_path / "rt.xlsx",
            memory_path=tmp_path / "mem.xlsx",
            session_metadata_path=tmp_path / "meta.xlsx",
            output_path=tmp_path / "features.xlsx",
        )
        assert result.empty

    def test_missing_files(self, tmp_path: Path):
        """Missing files should not crash."""
        result = aggregate_features(
            attention_path=tmp_path / "nonexistent.xlsx",
            reaction_path=tmp_path / "nonexistent2.xlsx",
            memory_path=tmp_path / "nonexistent3.xlsx",
            session_metadata_path=tmp_path / "nonexistent4.xlsx",
            output_path=tmp_path / "features.xlsx",
        )
        assert result.empty
