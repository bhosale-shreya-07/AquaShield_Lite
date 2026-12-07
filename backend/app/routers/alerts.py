"""Alert management, acknowledgement, and statistics endpoints."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.schemas import AlertAcknowledgeIn
from app.services.alert_service import AlertService
from app.services.auth_service import get_current_user
from app.utils.helpers import build_response
from app.utils.validators import validate_date_range, validate_device_id

router = APIRouter(
    prefix="/api/v1/alerts",
    tags=["Alerts"],
    dependencies=[Depends(get_current_user)],
)


@router.get("")
def list_alerts(
    device_id: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None, pattern="^(critical|warning|info)$"),
    alert_type: Optional[str] = Query(default=None),
    acknowledged: Optional[bool] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """List alerts with optional filtering and pagination."""
    try:
        clean_device_id = validate_device_id(device_id) if device_id is not None else None
        start_utc, end_utc = validate_date_range(start_date, end_date)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    service = AlertService(settings)
    result = service.list_alerts(
        db=db,
        device_id=clean_device_id,
        severity=severity,
        alert_type=alert_type,
        acknowledged=acknowledged,
        start_date=start_utc,
        end_date=end_utc,
        page=page,
        page_size=min(page_size, settings.max_page_size),
    )
    return build_response(
        success=True,
        message="Alerts retrieved successfully",
        data=result,
    )


@router.get("/active")
def list_active_alerts(
    device_id: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None, pattern="^(critical|warning|info)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """List all unacknowledged (active) alerts."""
    try:
        clean_device_id = validate_device_id(device_id) if device_id is not None else None
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    service = AlertService(settings)
    result = service.list_alerts(
        db=db,
        device_id=clean_device_id,
        severity=severity,
        acknowledged=False,
        page=page,
        page_size=min(page_size, settings.max_page_size),
    )
    return build_response(
        success=True,
        message="Active alerts retrieved successfully",
        data=result,
    )


@router.get("/statistics")
def get_alert_statistics(
    device_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Return aggregated alert statistics by severity, type, and acknowledgement status."""
    try:
        clean_device_id = validate_device_id(device_id) if device_id is not None else None
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    service = AlertService(settings)
    stats = service.get_alert_statistics(db=db, device_id=clean_device_id)
    return build_response(
        success=True,
        message="Alert statistics retrieved successfully",
        data=stats,
    )


@router.post("/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: int = Path(..., ge=1),
    payload: Optional[AlertAcknowledgeIn] = Body(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Acknowledge an active alert by ID."""
    service = AlertService(settings)
    acknowledged_by = payload.acknowledged_by if payload else "operator"
    note = payload.note if payload else None
    alert = service.acknowledge_alert(
        db=db,
        alert_id=alert_id,
        acknowledged_by=acknowledged_by,
        note=note,
    )
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert with ID {alert_id} not found",
        )
    return build_response(
        success=True,
        message="Alert acknowledged successfully",
        data=service.serialize_alert(alert),
    )
