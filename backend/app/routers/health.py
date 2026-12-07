"""Health check endpoint verifying API and SQLite database readiness."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import Alert, Device
from app.services.alert_service import AlertService
from app.utils.helpers import build_response, to_iso_utc, utc_now

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Return service health, SQLite connectivity, and active device/alert counts."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connectivity check failed",
        ) from exc

    AlertService(settings).check_disconnected_devices(db)
    total_devices = int(db.execute(select(func.count(Device.id))).scalar_one() or 0)
    online_devices = int(
        db.execute(select(func.count(Device.id)).where(Device.is_online.is_(True))).scalar_one() or 0
    )
    active_alerts = int(
        db.execute(select(func.count(Alert.id)).where(Alert.acknowledged.is_(False))).scalar_one() or 0
    )

    started_at = getattr(request.app.state, "started_at", None)
    uptime_seconds = (
        round((utc_now() - started_at).total_seconds(), 2) if started_at is not None else 0.0
    )

    return build_response(
        success=True,
        message="AquaShield Lite backend is healthy",
        data={
            "status": "healthy",
            "service": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "database": "connected",
            "timestamp": to_iso_utc(utc_now()),
            "uptime_seconds": uptime_seconds,
            "total_devices": total_devices,
            "online_devices": online_devices,
            "active_alerts": active_alerts,
        },
    )
