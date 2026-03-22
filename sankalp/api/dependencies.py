"""FastAPI dependency injection — model loading, config access."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from sankalp.config import Settings, get_settings
from sankalp.ml.inference import InferenceEngine


@lru_cache(maxsize=1)
def get_inference_engine() -> InferenceEngine | None:
    """Load the inference engine (singleton, cached).

    Returns None if model artifacts are not found — the API
    will still start but inference endpoints will return 503.
    """
    settings = get_settings()
    artifacts_dir = settings.artifacts_dir

    if not (artifacts_dir / settings.model_filename).exists():
        return None

    try:
        return InferenceEngine.from_directory(artifacts_dir)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(
            f"Failed to load inference engine: {e}"
        )
        return None


def require_engine(
    engine: InferenceEngine | None = None,
) -> InferenceEngine:
    """FastAPI dependency that ensures the inference engine is loaded.

    Raises HTTPException(503) if the model is not available.
    """
    from fastapi import HTTPException

    if engine is None:
        engine = get_inference_engine()

    if engine is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "Model not loaded. Train a model first with "
                "'python scripts/train_baseline.py'"
            ),
        )
    return engine
