"""Telemetry ingestion and retrieval endpoints."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.schemas import TelemetryIn
from app.services.alert_service import AlertService
from app.services.anomaly_detection import AnomalyDetectionService
from app.services.auth_service import get_current_user
from app.services.telemetry_service import TelemetryService
from app.utils.helpers import build_response
from app.utils.validators import validate_date_range, validate_device_id

router = APIRouter(prefix="/api/v1/telemetry", tags=["Telemetry"])


def _get_telemetry_service(request: Request, settings: Settings) -> TelemetryService:
    anomaly_service = getattr(request.app.state, "anomaly_service", None)
    if anomaly_service is None:
        anomaly_service = AnomalyDetectionService(settings)
        request.app.state.anomaly_service = anomaly_service
    else:
        anomaly_service.settings = settings
    return TelemetryService(
        alert_service=AlertService(settings),
        anomaly_service=anomaly_service,
        settings=settings,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def ingest_telemetry(
    payload: TelemetryIn,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Ingest a validated telemetry reading from an ESP32 node."""
    service = _get_telemetry_service(request, settings)
    result = service.ingest_telemetry(db=db, payload=payload)
    return build_response(
        success=True,
        message="Telemetry received successfully",
        data=result,
    )


@router.get("/latest", dependencies=[Depends(get_current_user)])
def get_latest_telemetry(
    request: Request,
    device_id: Optional[str] = Query(default=None, description="Filter by ESP32 device ID"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Retrieve the latest telemetry reading for a device or across all devices."""
    clean_device_id = None
    if device_id is not None:
        try:
            clean_device_id = validate_device_id(device_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    service = _get_telemetry_service(request, settings)
    latest = service.get_latest_telemetry(db=db, device_id=clean_device_id)

    if clean_device_id is not None and not latest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No telemetry found for device '{clean_device_id}'",
        )

    data = latest[0] if clean_device_id is not None else latest
    return build_response(
        success=True,
        message="Latest telemetry retrieved successfully",
        data=data,
    )


@router.get("/history", dependencies=[Depends(get_current_user)])
def get_telemetry_history(
    request: Request,
    device_id: Optional[str] = Query(default=None),
    sensor_status: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Retrieve paginated historical telemetry readings with optional filters."""
    try:
        clean_device_id = validate_device_id(device_id) if device_id is not None else None
        start_utc, end_utc = validate_date_range(start_date, end_date)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    capped_page_size = min(page_size, settings.max_page_size)
    service = _get_telemetry_service(request, settings)
    result = service.get_telemetry_history(
        db=db,
        device_id=clean_device_id,
        sensor_status=sensor_status,
        start_date=start_utc,
        end_date=end_utc,
        page=page,
        page_size=capped_page_size,
    )
    return build_response(
        success=True,
        message="Telemetry history retrieved successfully",
        data=result,
    )


@router.get("/statistics", dependencies=[Depends(get_current_user)])
def get_telemetry_statistics(
    request: Request,
    device_id: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Retrieve aggregated telemetry flow, volume, and event statistics."""
    try:
        clean_device_id = validate_device_id(device_id) if device_id is not None else None
        start_utc, end_utc = validate_date_range(start_date, end_date)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    service = _get_telemetry_service(request, settings)
    stats = service.get_telemetry_statistics(
        db=db,
        device_id=clean_device_id,
        start_date=start_utc,
        end_date=end_utc,
    )
    return build_response(
        success=True,
        message="Telemetry statistics retrieved successfully",
        data=stats,
    )
