"""Application configuration loaded from environment variables."""

import secrets
from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration settings for AquaShield Lite backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application metadata
    app_name: str = "AquaShield Lite Backend"
    app_version: str = "1.0.0"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    database_url: str = "sqlite:///./aquashield.db"

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Authentication (reads JWT_SECRET_KEY from environment; generates ephemeral key in dev if unset)
    jwt_secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    jwt_expire_minutes: int = Field(default=1440, ge=5, le=43200)

    # Device connectivity & alert suppression
    device_offline_threshold_seconds: int = Field(default=60, ge=5)
    alert_cooldown_seconds: int = Field(default=300, ge=0)

    # Flow & anomaly detection
    abnormal_flow_threshold_lpm: float = Field(default=5.0, gt=0.0)
    continuous_flow_min_readings: int = Field(default=4, ge=2)
    continuous_flow_min_duration_seconds: int = Field(default=20, ge=0)
    rolling_window_size: int = Field(default=10, ge=3)
    baseline_window_size: int = Field(default=50, ge=10)
    statistical_z_threshold: float = Field(default=3.0, gt=0.5)
    noise_spike_filter_window: int = Field(default=3, ge=1)
    max_sensor_flow_lpm: float = Field(default=50.0, gt=0.0)

    # Optional ML (Isolation Forest)
    ml_enabled: bool = True
    ml_min_training_samples: int = Field(default=50, ge=10)
    ml_contamination: float = Field(default=0.05, gt=0.0, lt=0.5)

    # API limits
    max_payload_bytes: int = Field(default=16384, ge=512)
    default_page_size: int = Field(default=50, ge=1, le=500)
    max_page_size: int = Field(default=500, ge=10, le=5000)

    @field_validator("jwt_secret_key", mode="before")
    @classmethod
    def ensure_non_empty_jwt_secret(cls, value: str | None) -> str:
        if value is None or not str(value).strip():
            return secrets.token_urlsafe(32)
        return str(value).strip()

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = value.strip().upper()
        return upper if upper in allowed else "INFO"

    @property
    def cors_origins_list(self) -> List[str]:
        """Return parsed list of allowed CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
