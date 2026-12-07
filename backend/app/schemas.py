"""Pydantic schemas for requests, responses, telemetry, alerts, analytics, and devices."""

from datetime import datetime
import re
from typing import Annotated, Any, Generic, Literal, Optional, TypeVar

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator

from app.utils.validators import (
    validate_device_id,
    validate_non_negative_float,
    validate_non_negative_int,
    validate_sensor_status,
    validate_strict_bool,
)

T = TypeVar("T")

StrictBoolean = Annotated[bool, BeforeValidator(lambda v: validate_strict_bool(v, "sensor flag"))]


class APIResponse(BaseModel, Generic[T]):
    """Standard AquaShield Lite API response envelope."""

    success: bool
    message: str
    data: Optional[T] = None
    errors: Optional[list[Any]] = None


class PaginationMeta(BaseModel):
    """Pagination metadata returned with paginated collections."""

    total: int
    page: int
    page_size: int
    total_pages: int


# ---------------------------------------------------------------------------
# Telemetry Schemas
# ---------------------------------------------------------------------------


class TelemetryIn(BaseModel):
    """Incoming JSON payload sent by the ESP32 node."""

    model_config = ConfigDict(extra="forbid")

    device_id: str
    flow_lpm: float
    total_litres: float
    leak_a: bool
    leak_b: bool
    tank_high: bool
    sensor_status: str
    uptime_seconds: int

    @field_validator("device_id", mode="before")
    @classmethod
    def check_device_id(cls, value: Any) -> str:
        return validate_device_id(value)

    @field_validator("flow_lpm", mode="before")
    @classmethod
    def check_flow_lpm(cls, value: Any) -> float:
        return validate_non_negative_float(value, "flow_lpm")

    @field_validator("total_litres", mode="before")
    @classmethod
    def check_total_litres(cls, value: Any) -> float:
        return validate_non_negative_float(value, "total_litres")

    @field_validator("leak_a", mode="before")
    @classmethod
    def check_leak_a(cls, value: Any) -> bool:
        return validate_strict_bool(value, "leak_a")

    @field_validator("leak_b", mode="before")
    @classmethod
    def check_leak_b(cls, value: Any) -> bool:
        return validate_strict_bool(value, "leak_b")

    @field_validator("tank_high", mode="before")
    @classmethod
    def check_tank_high(cls, value: Any) -> bool:
        return validate_strict_bool(value, "tank_high")

    @field_validator("sensor_status", mode="before")
    @classmethod
    def check_sensor_status(cls, value: Any) -> str:
        return validate_sensor_status(value)

    @field_validator("uptime_seconds", mode="before")
    @classmethod
    def check_uptime_seconds(cls, value: Any) -> int:
        return validate_non_negative_int(value, "uptime_seconds")


class TelemetryOut(BaseModel):
    """Serialized telemetry record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: str
    flow_lpm: float
    total_litres: float
    leak_a: bool
    leak_b: bool
    tank_high: bool
    sensor_status: str
    uptime_seconds: int
    timestamp: datetime


class TelemetryIngestResult(BaseModel):
    """Response payload returned after processing a telemetry reading."""

    id: int
    device_id: str
    flow_lpm: float
    total_litres: float
    leak_a: bool
    leak_b: bool
    tank_high: bool
    sensor_status: str
    uptime_seconds: int
    timestamp: datetime
    alerts_triggered: list[dict[str, Any]] = Field(default_factory=list)
    anomalies_detected: list[dict[str, Any]] = Field(default_factory=list)


class TelemetryHistoryData(BaseModel):
    """Paginated telemetry history container."""

    items: list[TelemetryOut]
    pagination: PaginationMeta


class TelemetryStatistics(BaseModel):
    """Aggregated telemetry statistics."""

    device_id: Optional[str] = None
    total_readings: int
    avg_flow_lpm: float
    min_flow_lpm: float
    max_flow_lpm: float
    latest_total_litres: float
    estimated_volume_litres: float
    leak_a_events: int
    leak_b_events: int
    tank_high_events: int
    sensor_error_readings: int
    first_reading_at: Optional[datetime] = None
    last_reading_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Alert Schemas
# ---------------------------------------------------------------------------


class AlertOut(BaseModel):
    """Serialized alert record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: str
    alert_type: str
    severity: str
    message: str
    details: Optional[dict[str, Any]] = None
    acknowledged: bool
    acknowledged_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
    acknowledgement_note: Optional[str] = None
    occurrence_count: int
    created_at: datetime
    last_triggered_at: datetime


class AlertAcknowledgeIn(BaseModel):
    """Optional payload when acknowledging an alert."""

    model_config = ConfigDict(extra="forbid")

    acknowledged_by: Optional[str] = Field(default="operator", max_length=64)
    note: Optional[str] = Field(default=None, max_length=500)


class AlertListData(BaseModel):
    """Paginated alert collection."""

    items: list[AlertOut]
    pagination: PaginationMeta


class AlertStatistics(BaseModel):
    """Summary statistics for system alerts."""

    total_alerts: int
    active_alerts: int
    acknowledged_alerts: int
    by_severity: dict[str, int]
    by_type: dict[str, int]


# ---------------------------------------------------------------------------
# Device Schemas
# ---------------------------------------------------------------------------


class DeviceOut(BaseModel):
    """Device connectivity and latest telemetry summary."""

    device_id: str
    name: Optional[str] = None
    location: Optional[str] = None
    is_online: bool
    connection_status: Literal["online", "offline"]
    last_seen_at: datetime
    seconds_since_last_seen: float
    last_uptime_seconds: int
    last_sensor_status: str
    active_alerts_count: int
    latest_telemetry: Optional[TelemetryOut] = None
    created_at: datetime
    updated_at: datetime


class DeviceListData(BaseModel):
    """Paginated device list."""

    items: list[DeviceOut]
    pagination: PaginationMeta


# ---------------------------------------------------------------------------
# Analytics & Anomaly Detection Schemas
# ---------------------------------------------------------------------------


class MLModelStatus(BaseModel):
    """Transparency metadata for the optional Isolation Forest ML detector."""

    enabled: bool
    available: bool
    trained: bool
    model_type: str = "IsolationForest"
    labelled_sample_count: int
    min_required_samples: int
    message: str


class AnomalyEventOut(BaseModel):
    """Serialized anomaly event."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: str
    telemetry_id: Optional[int] = None
    anomaly_type: str
    severity: str
    detection_method: str
    score: float
    flow_lpm: float
    rolling_avg_lpm: float
    baseline_lpm: float
    description: str
    ml_used: bool
    label: Optional[str] = None
    labelled_at: Optional[datetime] = None
    label_notes: Optional[str] = None
    created_at: datetime


class LabelObservationIn(BaseModel):
    """Payload to record a labelled normal or abnormal observation for future ML training."""

    model_config = ConfigDict(extra="forbid")

    device_id: str
    flow_lpm: float
    total_litres: float
    rolling_avg_lpm: float = 0.0
    leak_a: bool = False
    leak_b: bool = False
    tank_high: bool = False
    label: Literal["normal", "abnormal"]
    telemetry_id: Optional[int] = None
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("device_id", mode="before")
    @classmethod
    def check_device_id(cls, value: Any) -> str:
        return validate_device_id(value)

    @field_validator("flow_lpm", "total_litres", "rolling_avg_lpm", mode="before")
    @classmethod
    def check_non_neg_float(cls, value: Any, info) -> float:
        return validate_non_negative_float(value, info.field_name)

    @field_validator("leak_a", "leak_b", "tank_high", mode="before")
    @classmethod
    def check_bools(cls, value: Any, info) -> bool:
        return validate_strict_bool(value, info.field_name)


class LabelledObservationOut(BaseModel):
    """Serialized labelled observation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: str
    telemetry_id: Optional[int] = None
    flow_lpm: float
    total_litres: float
    rolling_avg_lpm: float
    leak_a: bool
    leak_b: bool
    tank_high: bool
    label: str
    notes: Optional[str] = None
    created_at: datetime


# ---------------------------------------------------------------------------
# Authentication Schemas
# ---------------------------------------------------------------------------

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserRegisterIn(BaseModel):
    """Registration payload for creating a new AquaShield Lite user account."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=6, max_length=128)

    @field_validator("full_name", mode="before")
    @classmethod
    def clean_full_name(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValueError("full_name must be a string")
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("full_name must be at least 2 characters")
        return cleaned

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValueError("email must be a string")
        cleaned = value.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Please provide a valid email address")
        return cleaned


class UserLoginIn(BaseModel):
    """Login credentials payload."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValueError("email must be a string")
        cleaned = value.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Please provide a valid email address")
        return cleaned


class UserOut(BaseModel):
    """Public user profile returned by authentication endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: Optional[datetime] = None


class AuthTokenOut(BaseModel):
    """JWT access token and user metadata returned on login or registration."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut

