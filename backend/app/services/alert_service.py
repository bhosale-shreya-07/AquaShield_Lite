"""Alert generation, duplicate suppression, acknowledgement, and connectivity tracking."""

import logging
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models import Alert, Device
from app.utils.helpers import build_pagination_meta, safe_json_dumps, safe_json_loads, utc_now

logger = logging.getLogger(__name__)

ALERT_TYPE_LEAK_A = "LEAK_A"
ALERT_TYPE_LEAK_B = "LEAK_B"
ALERT_TYPE_TANK_HIGH = "TANK_HIGH"
ALERT_TYPE_ABNORMAL_FLOW = "ABNORMAL_FLOW"
ALERT_TYPE_SENSOR_FAILURE = "SENSOR_FAILURE"
ALERT_TYPE_DEVICE_OFFLINE = "DEVICE_OFFLINE"

SEVERITY_CRITICAL = "critical"
SEVERITY_WARNING = "warning"
SEVERITY_INFO = "info"


class AlertService:
    """Manages creation, deduplication, querying, and acknowledgement of alerts."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    def create_or_suppress_alert(
        self,
        db: Session,
        device_id: str,
        alert_type: str,
        severity: str,
        message: str,
        details: Optional[dict[str, Any]] = None,
        now: Optional[datetime] = None,
    ) -> tuple[Alert, bool]:
        """Create a new alert or suppress duplicates if an active/cooldown alert exists.

        Returns a tuple of (alert, created_new) where created_new is True when a new
        alert record was inserted, or False when suppressed into an existing alert.
        """
        current_time = now or utc_now()

        active_stmt = (
            select(Alert)
            .where(
                Alert.device_id == device_id,
                Alert.alert_type == alert_type,
                Alert.acknowledged.is_(False),
            )
            .order_by(Alert.created_at.desc())
            .limit(1)
        )
        existing_active = db.execute(active_stmt).scalar_one_or_none()
        if existing_active is not None:
            existing_active.occurrence_count += 1
            existing_active.last_triggered_at = current_time
            existing_active.message = message
            if details is not None:
                existing_active.details_json = safe_json_dumps(details)
            db.flush()
            logger.debug(
                "Suppressed duplicate active alert %s for device %s (count=%d)",
                alert_type,
                device_id,
                existing_active.occurrence_count,
            )
            return existing_active, False

        if self.settings.alert_cooldown_seconds > 0:
            cooldown_cutoff = current_time - timedelta(seconds=self.settings.alert_cooldown_seconds)
            recent_stmt = (
                select(Alert)
                .where(
                    Alert.device_id == device_id,
                    Alert.alert_type == alert_type,
                    Alert.last_triggered_at >= cooldown_cutoff,
                )
                .order_by(Alert.last_triggered_at.desc())
                .limit(1)
            )
            recent_alert = db.execute(recent_stmt).scalar_one_or_none()
            if recent_alert is not None:
                recent_alert.occurrence_count += 1
                recent_alert.last_triggered_at = current_time
                db.flush()
                logger.debug(
                    "Suppressed cooldown alert %s for device %s within %ds",
                    alert_type,
                    device_id,
                    self.settings.alert_cooldown_seconds,
                )
                return recent_alert, False

        alert = Alert(
            device_id=device_id,
            alert_type=alert_type,
            severity=severity,
            message=message,
            details_json=safe_json_dumps(details),
            acknowledged=False,
            occurrence_count=1,
            created_at=current_time,
            last_triggered_at=current_time,
        )
        db.add(alert)
        db.flush()
        logger.warning(
            "Alert triggered [%s] (%s) for device %s: %s",
            severity.upper(),
            alert_type,
            device_id,
            message,
        )
        return alert, True

    def check_disconnected_devices(
        self,
        db: Session,
        now: Optional[datetime] = None,
    ) -> list[dict[str, Any]]:
        """Identify devices exceeding offline threshold and emit DEVICE_OFFLINE alerts."""
        current_time = now or utc_now()
        cutoff = current_time - timedelta(seconds=self.settings.device_offline_threshold_seconds)

        stale_devices = db.execute(
            select(Device).where(Device.last_seen_at < cutoff)
        ).scalars().all()

        offline_events: list[dict[str, Any]] = []
        changed = False
        for device in stale_devices:
            elapsed = (current_time - device.last_seen_at).total_seconds()
            if device.is_online:
                device.is_online = False
                changed = True

            alert, created = self.create_or_suppress_alert(
                db=db,
                device_id=device.device_id,
                alert_type=ALERT_TYPE_DEVICE_OFFLINE,
                severity=SEVERITY_WARNING,
                message=(
                    f"Device {device.device_id} has not reported telemetry for "
                    f"{int(elapsed)}s (threshold: {self.settings.device_offline_threshold_seconds}s). "
                    "Local ESP32 buzzer/LED protection remains active."
                ),
                details={
                    "last_seen_at": device.last_seen_at.isoformat(),
                    "seconds_offline": round(elapsed, 2),
                    "threshold_seconds": self.settings.device_offline_threshold_seconds,
                },
                now=current_time,
            )
            if created:
                changed = True
            offline_events.append(
                {
                    "device_id": device.device_id,
                    "alert_id": alert.id,
                    "seconds_offline": round(elapsed, 2),
                }
            )

        if changed:
            db.commit()
        return offline_events

    def acknowledge_alert(
        self,
        db: Session,
        alert_id: int,
        acknowledged_by: Optional[str] = "operator",
        note: Optional[str] = None,
    ) -> Optional[Alert]:
        """Acknowledge an alert by ID. Returns None if the alert does not exist."""
        alert = db.execute(select(Alert).where(Alert.id == alert_id)).scalar_one_or_none()
        if alert is None:
            return None

        if not alert.acknowledged:
            alert.acknowledged = True
            alert.acknowledged_at = utc_now()
            alert.acknowledged_by = acknowledged_by or "operator"
            alert.acknowledgement_note = note
            db.commit()
            db.refresh(alert)
            logger.info("Alert %d acknowledged by %s", alert_id, alert.acknowledged_by)
        return alert

    def list_alerts(
        self,
        db: Session,
        device_id: Optional[str] = None,
        severity: Optional[str] = None,
        alert_type: Optional[str] = None,
        acknowledged: Optional[bool] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        """Query alerts with filtering and pagination."""
        self.check_disconnected_devices(db)

        stmt = select(Alert)
        count_stmt = select(func.count(Alert.id))

        filters = []
        if device_id:
            filters.append(Alert.device_id == device_id)
        if severity:
            filters.append(Alert.severity == severity.lower())
        if alert_type:
            filters.append(Alert.alert_type == alert_type.upper())
        if acknowledged is not None:
            filters.append(Alert.acknowledged.is_(acknowledged))
        if start_date:
            filters.append(Alert.created_at >= start_date)
        if end_date:
            filters.append(Alert.created_at <= end_date)

        for condition in filters:
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)

        total = int(db.execute(count_stmt).scalar_one() or 0)
        offset = (page - 1) * page_size
        rows = (
            db.execute(
                stmt.order_by(Alert.created_at.desc(), Alert.id.desc())
                .offset(offset)
                .limit(page_size)
            )
            .scalars()
            .all()
        )

        return {
            "items": [self.serialize_alert(row) for row in rows],
            "pagination": build_pagination_meta(total=total, page=page, page_size=page_size),
        }

    def get_alert_statistics(
        self,
        db: Session,
        device_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Compute counts of alerts grouped by status, severity, and type."""
        self.check_disconnected_devices(db)

        stmt = select(Alert)
        if device_id:
            stmt = stmt.where(Alert.device_id == device_id)

        alerts = db.execute(stmt).scalars().all()
        by_severity: dict[str, int] = {}
        by_type: dict[str, int] = {}
        active_count = 0
        acknowledged_count = 0

        for alert in alerts:
            if alert.acknowledged:
                acknowledged_count += 1
            else:
                active_count += 1
            by_severity[alert.severity] = by_severity.get(alert.severity, 0) + 1
            by_type[alert.alert_type] = by_type.get(alert.alert_type, 0) + 1

        return {
            "total_alerts": len(alerts),
            "active_alerts": active_count,
            "acknowledged_alerts": acknowledged_count,
            "by_severity": by_severity,
            "by_type": by_type,
        }

    @staticmethod
    def serialize_alert(alert: Alert) -> dict[str, Any]:
        """Convert Alert ORM object into API-ready dictionary."""
        return {
            "id": alert.id,
            "device_id": alert.device_id,
            "alert_type": alert.alert_type,
            "severity": alert.severity,
            "message": alert.message,
            "details": safe_json_loads(alert.details_json),
            "acknowledged": alert.acknowledged,
            "acknowledged_at": alert.acknowledged_at,
            "acknowledged_by": alert.acknowledged_by,
            "acknowledgement_note": alert.acknowledgement_note,
            "occurrence_count": alert.occurrence_count,
            "created_at": alert.created_at,
            "last_triggered_at": alert.last_triggered_at,
        }
