"""Pytest fixtures providing isolated SQLite databases and TestClient instances."""

from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.database import create_db_engine, get_db, init_db
from app.main import create_app


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    """Return path to an isolated temporary SQLite database file."""
    return tmp_path / "test_aquashield.db"


@pytest.fixture()
def test_settings(db_path: Path) -> Settings:
    """Create test-specific settings pointing to temporary SQLite database."""
    return Settings(
        database_url=f"sqlite:///{db_path.as_posix()}",
        environment="test",
        device_offline_threshold_seconds=30,
        alert_cooldown_seconds=300,
        abnormal_flow_threshold_lpm=5.0,
        continuous_flow_min_readings=4,
        continuous_flow_min_duration_seconds=15,
        rolling_window_size=5,
        baseline_window_size=20,
        noise_spike_filter_window=3,
        max_sensor_flow_lpm=50.0,
        ml_enabled=True,
        ml_min_training_samples=50,
    )


@pytest.fixture()
def db_session_factory(test_settings: Settings):
    """Create SQLAlchemy engine and session factory for the temporary SQLite DB."""
    engine = create_db_engine(test_settings.database_url)
    init_db(engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)
    try:
        yield factory
    finally:
        engine.dispose()


@pytest.fixture()
def db_session(db_session_factory) -> Generator[Session, None, None]:
    """Yield a clean SQLAlchemy Session."""
    session = db_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def anon_client(test_settings: Settings, db_session_factory) -> Generator[TestClient, None, None]:
    """Provide an unauthenticated FastAPI TestClient wired to the isolated test SQLite DB."""
    application = create_app(custom_settings=test_settings)

    def override_get_db() -> Generator[Session, None, None]:
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    def override_get_settings() -> Settings:
        return test_settings

    application.dependency_overrides[get_db] = override_get_db
    application.dependency_overrides[get_settings] = override_get_settings

    with TestClient(application) as test_client:
        yield test_client


@pytest.fixture()
def client(anon_client: TestClient) -> Generator[TestClient, None, None]:
    """Provide an authenticated FastAPI TestClient with a valid operator Bearer token."""
    reg_res = anon_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Operator",
            "email": "operator@aquashield.local",
            "password": "StrongPassword123",
        },
    )
    assert reg_res.status_code == 201
    token = reg_res.json()["data"]["access_token"]
    anon_client.headers.update({"Authorization": f"Bearer {token}"})
    yield anon_client
