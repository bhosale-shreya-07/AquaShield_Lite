"""Shared helper functions for pagination, timestamps, and response formatting."""

import json
import math
from datetime import datetime, timezone
from typing import Any, Dict, Optional


def utc_now() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def to_iso_utc(dt: datetime | None) -> str | None:
    """Format a datetime as ISO-8601 UTC string with Z suffix."""
    if dt is None:
        return None
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    return aware.isoformat().replace("+00:00", "Z")


def build_response(
    success: bool,
    message: str,
    data: Any = None,
    errors: Optional[list[Any]] = None,
) -> Dict[str, Any]:
    """Construct a consistent JSON API response envelope."""
    payload: Dict[str, Any] = {
        "success": success,
        "message": message,
        "data": data,
    }
    if errors is not None:
        payload["errors"] = errors
    return payload


def build_pagination_meta(total: int, page: int, page_size: int) -> Dict[str, int]:
    """Compute pagination metadata for list endpoints."""
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 0
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def safe_json_dumps(data: Any) -> str | None:
    """Serialize details dict to JSON safely."""
    if data is None:
        return None
    return json.dumps(data, default=str)


def safe_json_loads(raw: str | None) -> Any:
    """Parse JSON string safely, returning None on empty input."""
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"raw": raw}


def round_metric(value: float | None, digits: int = 4) -> float:
    """Round numeric metrics safely, defaulting None/NaN to 0.0."""
    if value is None or not math.isfinite(value):
        return 0.0
    return round(float(value), digits)
