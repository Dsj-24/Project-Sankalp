"""Application configuration via pydantic-settings."""

from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Sankalp application settings.

    Values can be overridden via environment variables prefixed with ``SANKALP_``.
    """

    # Paths
    base_dir: Path = Path(__file__).parent.parent.resolve()
    artifacts_dir: Path = Path(__file__).parent.parent.resolve() / "artifacts"
    data_dir: Path = Path(__file__).parent.parent.resolve() / "data" / "seed"

    # Model
    model_filename: str = "model.pth"
    scaler_filename: str = "scaler.pkl"
    meta_filename: str = "meta.pkl"

    # Risk thresholds
    risk_threshold_low: float = 0.33
    risk_threshold_high: float = 0.66
    default_prediction_threshold: float = 0.5

    # API
    api_title: str = "Sankalp ADHD Screening API"
    api_version: str = "0.1.0"
    cors_origins: list[str] = ["*"]

    model_config = {"env_prefix": "SANKALP_"}

    @property
    def model_path(self) -> Path:
        return self.artifacts_dir / self.model_filename

    @property
    def scaler_path(self) -> Path:
        return self.artifacts_dir / self.scaler_filename

    @property
    def meta_path(self) -> Path:
        return self.artifacts_dir / self.meta_filename


def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
