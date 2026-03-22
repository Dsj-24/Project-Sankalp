"""FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path

from sankalp.config import get_settings
from sankalp.api.schemas import HealthResponse
from sankalp.api.dependencies import get_inference_engine
from sankalp.api.routes import sessions, inference, reports


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup/shutdown lifecycle.

    Eagerly loads the inference engine on startup (if model artifacts
    are available), so the first request isn't slow.
    """
    # Startup: Initialize Database
    from sankalp.core.database import Base, engine
    Base.metadata.create_all(bind=engine)
    print("[OK] Database initialized")

    # Startup: pre-load the model
    engine = get_inference_engine()
    if engine is not None:
        print(f"✅ Neuroformer loaded ({len(engine.feature_columns)} features)")
    else:
        print("⚠️  Model artifacts not found — inference endpoints will return 503")
        print("   Train a model first: python scripts/train_baseline.py")
    yield
    # Shutdown: nothing to clean up yet


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.api_title,
        version=settings.api_version,
        description=(
            "Sankalp ADHD Screening API — game-based cognitive assessment "
            "with Neuroformer risk prediction."
        ),
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routes
    app.include_router(sessions.router)
    app.include_router(inference.router)
    app.include_router(reports.router)

    # Static UI Frontend
    static_dir = Path(__file__).parent / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

    @app.get("/health", response_model=HealthResponse, tags=["health"])
    def health_check() -> HealthResponse:
        """Health check endpoint."""
        engine = get_inference_engine()
        return HealthResponse(
            status="ok",
            version=settings.api_version,
            model_loaded=engine is not None,
        )

    return app


# Module-level app instance for ``uvicorn sankalp.api.main:app``
app = create_app()
