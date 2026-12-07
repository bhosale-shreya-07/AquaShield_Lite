"""Device registration status and connectivity endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import Alert, Device, Telemetry
from app.services.alert_service import AlertService
from app.services.auth_service import get_current_user
from app.services.telemetry_service import TelemetryService
from app.utils.helpers import build_pagination_meta, build_response, round_metric, utc_now
from app.utils.validators import validate_device_id

router = APIRouter(
    prefix="/api/v1/devices",
    tags=["Devices"],
    dependencies=[Depends(get_current_user)],
)


def _serialize_device(db: Session, device: Device) -> dict:
    now = utc_now()
    seconds_since = max(0.0, (now - device.last_seen_at).total_seconds())

    active_alerts_count = int(
        db.execute(
            select(func.count(Alert.id)).where(
                Alert.device_id == device.device_id,
                Alert.acknowledged.is_(False),
            )
        ).scalar_one()
        or 0
    )
    latest_row = db.execute(
        select(Telemetry)
        .where(Telemetry.device_id == device.device_id)
        .order_by(Telemetry.timestamp.desc(), Telemetry.id.desc())
        .limit(1)
    ).scalar_one_or_none()

    return {
        "device_id": device.device_id,
        "name": device.name,
        "location": device.location,
        "is_online": device.is_online,
        "connection_status": "online" if device.is_online else "offline",
        "last_seen_at": device.last_seen_at,
        "seconds_since_last_seen": round_metric(seconds_since, 2),
        "last_uptime_seconds": device.last_uptime_seconds,
        "last_sensor_status": device.last_sensor_status,
        "active_alerts_count": active_alerts_count,
        "latest_telemetry": TelemetryService.serialize_telemetry(latest_row) if latest_row else None,
        "created_at": device.created_at,
        "updated_at": device.updated_at,
    }


@router.get("")
def list_devices(
    status_filter: Optional[str] = Query(
        default=None, alias="status", pattern="^(online|offline)$"
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """List all registered ESP32 devices and evaluate connectivity status."""
    AlertService(settings).check_disconnected_devices(db)

    stmt = select(Device)
    count_stmt = select(func.count(Device.id))

    if status_filter == "online":
        stmt = stmt.where(Device.is_online.is_(True))
        count_stmt = count_stmt.where(Device.is_online.is_(True))
    elif status_filter == "offline":
        stmt = stmt.where(Device.is_online.is_(False))
        count_stmt = count_stmt.where(Device.is_online.is_(False))

    total = int(db.execute(count_stmt).scalar_one() or 0)
    offset = (page - 1) * page_size
    devices = (
        db.execute(
            stmt.order_by(Device.last_seen_at.desc(), Device.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        .scalars()
        .all()
    )

    return build_response(
        success=True,
        message="Devices retrieved successfully",
        data={
            "items": [_serialize_device(db, d) for d in devices],
            "pagination": build_pagination_meta(
                total=total,
                page=page,
                page_size=min(page_size, settings.max_page_size),
            ),
        },
    )


@router.get("/{device_id}")
def get_device(
    device_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Retrieve status, connectivity, and latest telemetry for a single device."""
    try:
        clean_id = validate_device_id(device_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    AlertService(settings).check_disconnected_devices(db)

    device = db.execute(select(Device).where(Device.device_id == clean_id)).scalar_one_or_none()
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device '{clean_id}' not found",
        )

    return build_response(
        success=True,
        message="Device retrieved successfully",
        data=_serialize_device(db, device),
    )
