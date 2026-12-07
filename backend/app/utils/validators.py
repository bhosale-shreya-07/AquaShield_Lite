"""Custom input validators for ESP32 telemetry and query parameters."""

import math
import re
from datetime import datetime, timezone
from typing import Any

DEVICE_ID_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$")
SENSOR_STATUS_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,32}$")


def validate_strict_bool(value: Any, field_name: str = "field") -> bool:
    """Ensure a sensor flag is an actual JSON boolean rather than a coerced string or integer."""
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean (true or false)")
    return value


def validate_non_negative_float(value: Any, field_name: str = "field") -> float:
    """Validate that value is a finite non-negative number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a numeric value")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{field_name} must be a finite number")
    if numeric < 0.0:
        raise ValueError(f"{field_name} cannot be negative")
    return numeric


def validate_non_negative_int(value: Any, field_name: str = "field") -> int:
    """Validate that value is a non-negative integer (rejecting booleans and floats)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if value < 0:
        raise ValueError(f"{field_name} cannot be negative")
    return value


def validate_device_id(value: Any) -> str:
    """Validate and normalize ESP32 device identifier."""
    if not isinstance(value, str):
        raise ValueError("device_id must be a string")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("device_id cannot be empty")
    if not DEVICE_ID_PATTERN.match(cleaned):
        raise ValueError(
            "device_id must be 1-64 characters, start with alphanumeric, and contain only letters, digits, '.', '-', or '_'"
        )
    return cleaned


def validate_sensor_status(value: Any) -> str:
    """Validate and normalize the ESP32 sensor_status string."""
    if not isinstance(value, str):
        raise ValueError("sensor_status must be a string")
    cleaned = value.strip().lower()
    if not cleaned:
        raise ValueError("sensor_status cannot be empty")
    if not SENSOR_STATUS_PATTERN.match(cleaned):
        raise ValueError(
            "sensor_status must be 1-32 characters containing only letters, digits, '-', or '_'"
        )
    return cleaned


def normalize_utc_datetime(dt: datetime | None) -> datetime | None:
    """Ensure datetime is timezone-aware in UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def validate_date_range(
    start_date: datetime | None,
    end_date: datetime | None,
) -> tuple[datetime | None, datetime | None]:
    """Normalize start/end timestamps to UTC and ensure start_date <= end_date."""
    start_utc = normalize_utc_datetime(start_date)
    end_utc = normalize_utc_datetime(end_date)
    if start_utc is not None and end_utc is not None and start_utc > end_utc:
        raise ValueError("start_date must be earlier than or equal to end_date")
    return start_utc, end_utc
