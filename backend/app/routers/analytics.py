"""Analytics, time-series, water consumption, anomaly, and ML training endpoints."""

from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.schemas import LabelObservationIn
from app.services.alert_service import AlertService
from app.services.analytics_service import AnalyticsService
from app.services.anomaly_detection import AnomalyDetectionService
from app.services.auth_service import get_current_user
from app.services.telemetry_service import TelemetryService
from app.utils.helpers import build_response
from app.utils.validators import validate_date_range, validate_device_id

router = APIRouter(
    prefix="/api/v1/analytics",
    tags=["Analytics"],
    dependencies=[Depends(get_current_user)],
)


class LabelAnomalyIn(BaseModel):
    """Request body for labelling an existing anomaly event."""

    model_config = ConfigDict(extra="forbid")

    label: Literal["normal", "abnormal"]
    notes: Optional[str] = Field(default=None, max_length=500)


def _get_analytics_service(request: Request, settings: Settings) -> AnalyticsService:
    anomaly_service = getattr(request.app.state, "anomaly_service", None)
    if anomaly_service is None:
        anomaly_service = AnomalyDetectionService(settings)
        request.app.state.anomaly_service = anomaly_service
    else:
        anomaly_service.settings = settings
    alert_service = AlertService(settings)
    telemetry_service = TelemetryService(
        alert_service=alert_service,
        anomaly_service=anomaly_service,
        settings=settings,
    )
    return AnalyticsService(
        telemetry_service=telemetry_service,
        alert_service=alert_service,
        anomaly_service=anomaly_service,
        settings=settings,
    )


@router.get("/summary")
def get_analytics_summary(
    request: Request,
    device_id: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Return overall system summary covering flow, alerts, devices, anomalies, and ML status."""
    try:
        clean_device_id = validate_device_id(device_id) if device_id is not None else None
        start_utc, end_utc = validate_date_range(start_date, end_date)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    service = _get_analytics_service(request, settings)
    summary = service.get_summary(
        db=db,
        device_id=clean_device_id,
        start_date=start_utc,
        end_date=end_utc,
    )
    return build_response(
        success=True,
        message="Analytics summary retrieved successfully",
        data=summary,
    )


@router.get("/flow-series")
def get_flow_series(
    request: Request,
    device_id: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=2000),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Return chronological flow readings with rolling averages and noise-filtered values."""
    try:
        clean_device_id = validate_device_id(device_id) if device_id is not None else None
        start_utc, end_utc = validate_date_range(start_date, end_date)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    service = _get_analytics_service(request, settings)
    series = service.get_flow_series(
        db=db,
        device_id=clean_device_id,
        start_date=start_utc,
        end_date=end_utc,
        limit=limit,
    )
    return build_response(
        success=True,
        message="Flow time-series retrieved successfully",
        data=series,
    )


@router.get("/water-usage")
def get_water_usage(
    request: Request,
    device_id: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    granularity: str = Query(default="hour", pattern="^(hour|day)$"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Return historical water consumption aggregated by hour or day."""
    try:
        clean_device_id = validate_device_id(device_id) if device_id is not None else None
        start_utc, end_utc = validate_date_range(start_date, end_date)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    service = _get_analytics_service(request, settings)
    usage = service.get_water_usage(
        db=db,
        device_id=clean_device_id,
        start_date=start_utc,
        end_date=end_utc,
        granularity=granularity,
    )
    return build_response(
        success=True,
        message="Water usage analytics retrieved successfully",
        data=usage,
    )


@router.get("/anomalies")
def get_anomalies(
    request: Request,
    device_id: Optional[str] = Query(default=None),
    anomaly_type: Optional[str] = Query(default=None),
    detection_method: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """List detected anomalies along with current Isolation Forest ML readiness status."""
    try:
        clean_device_id = validate_device_id(device_id) if device_id is not None else None
        start_utc, end_utc = validate_date_range(start_date, end_date)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    service = _get_analytics_service(request, settings)
    result = service.get_anomalies(
        db=db,
        device_id=clean_device_id,
        anomaly_type=anomaly_type,
        detection_method=detection_method,
        start_date=start_utc,
        end_date=end_utc,
        page=page,
        page_size=min(page_size, settings.max_page_size),
    )
    return build_response(
        success=True,
        message="Anomaly analytics retrieved successfully",
        data=result,
    )


@router.post("/observations", status_code=status.HTTP_201_CREATED)
def record_labelled_observation(
    payload: LabelObservationIn,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Collect a labelled normal or abnormal observation for future ML training."""
    service = _get_analytics_service(request, settings)
    obs = service.anomaly_service.record_labelled_observation(
        db=db,
        device_id=payload.device_id,
        flow_lpm=payload.flow_lpm,
        total_litres=payload.total_litres,
        rolling_avg_lpm=payload.rolling_avg_lpm,
        leak_a=payload.leak_a,
        leak_b=payload.leak_b,
        tank_high=payload.tank_high,
        label=payload.label,
        telemetry_id=payload.telemetry_id,
        notes=payload.notes,
    )
    return build_response(
        success=True,
        message="Labelled observation recorded successfully",
        data={
            "id": obs.id,
            "device_id": obs.device_id,
            "label": obs.label,
            "ml_status": service.anomaly_service.get_ml_status(db),
        },
    )


@router.post("/anomalies/{anomaly_id}/label")
def label_anomaly_event(
    payload: LabelAnomalyIn,
    request: Request,
    anomaly_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Label an existing anomaly event as 'normal' or 'abnormal' for future ML training."""
    service = _get_analytics_service(request, settings)
    event = service.anomaly_service.label_anomaly_event(
        db=db,
        anomaly_id=anomaly_id,
        label=payload.label,
        notes=payload.notes,
    )
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Anomaly event with ID {anomaly_id} not found",
        )
    return build_response(
        success=True,
        message="Anomaly event labelled successfully",
        data=service.anomaly_service.serialize_anomaly(event),
    )


@router.post("/model/train")
def train_anomaly_model(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Train the optional Isolation Forest model when sufficient labelled observations exist."""
    service = _get_analytics_service(request, settings)
    result = service.anomaly_service.train_isolation_forest(db)
    return build_response(
        success=True,
        message=result["reason"],
        data={
            **result,
            "ml_status": service.anomaly_service.get_ml_status(db),
        },
    )
