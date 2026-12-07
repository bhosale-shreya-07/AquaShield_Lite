"""Telemetry ingestion, persistence, query, and hardware alert evaluation service."""

import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models import AnomalyEvent, Device, Telemetry
from app.schemas import TelemetryIn
from app.services.alert_service import (
    ALERT_TYPE_LEAK_A,
    ALERT_TYPE_LEAK_B,
    ALERT_TYPE_SENSOR_FAILURE,
    ALERT_TYPE_TANK_HIGH,
    SEVERITY_CRITICAL,
    SEVERITY_WARNING,
    AlertService,
)
from app.services.anomaly_detection import AnomalyDetectionService
from app.utils.helpers import build_pagination_meta, round_metric, utc_now

logger = logging.getLogger(__name__)


class TelemetryService:
    """Handles ESP32 telemetry ingestion, device registration, and history/stats queries."""

    def __init__(
        self,
        alert_service: Optional[AlertService] = None,
        anomaly_service: Optional[AnomalyDetectionService] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.alert_service = alert_service or AlertService(self.settings)
        self.anomaly_service = anomaly_service or AnomalyDetectionService(self.settings)

    def ingest_telemetry(self, db: Session, payload: TelemetryIn) -> dict[str, Any]:
        """Validate, persist, and evaluate an incoming ESP32 telemetry packet."""
        now = utc_now()

        # Upsert device record and update connectivity state
        device = db.execute(
            select(Device).where(Device.device_id == payload.device_id)
        ).scalar_one_or_none()
        if device is None:
            device = Device(
                device_id=payload.device_id,
                name=f"AquaShield Node ({payload.device_id})",
                is_online=True,
                last_seen_at=now,
                last_uptime_seconds=payload.uptime_seconds,
                last_sensor_status=payload.sensor_status,
                created_at=now,
                updated_at=now,
            )
            db.add(device)
            db.flush()
            logger.info("Registered new ESP32 device: %s", payload.device_id)
        else:
            device.is_online = True
            device.last_seen_at = now
            device.last_uptime_seconds = payload.uptime_seconds
            device.last_sensor_status = payload.sensor_status
            device.updated_at = now

        reading = Telemetry(
            device_id=payload.device_id,
            flow_lpm=payload.flow_lpm,
            total_litres=payload.total_litres,
            leak_a=payload.leak_a,
            leak_b=payload.leak_b,
            tank_high=payload.tank_high,
            sensor_status=payload.sensor_status,
            uptime_seconds=payload.uptime_seconds,
            timestamp=now,
        )
        db.add(reading)
        db.flush()

        triggered_alerts: list[dict[str, Any]] = []

        # A. Leak Detection (Probe A & Probe B)
        if payload.leak_a:
            alert, created = self.alert_service.create_or_suppress_alert(
                db=db,
                device_id=payload.device_id,
                alert_type=ALERT_TYPE_LEAK_A,
                severity=SEVERITY_CRITICAL,
                message=f"CRITICAL: Water leakage detected on Probe A for device {payload.device_id}.",
                details={"probe": "A", "flow_lpm": payload.flow_lpm, "total_litres": payload.total_litres},
                now=now,
            )
            triggered_alerts.append(
                {"id": alert.id, "alert_type": alert.alert_type, "severity": alert.severity, "created": created}
            )

        if payload.leak_b:
            alert, created = self.alert_service.create_or_suppress_alert(
                db=db,
                device_id=payload.device_id,
                alert_type=ALERT_TYPE_LEAK_B,
                severity=SEVERITY_CRITICAL,
                message=f"CRITICAL: Water leakage detected on Probe B for device {payload.device_id}.",
                details={"probe": "B", "flow_lpm": payload.flow_lpm, "total_litres": payload.total_litres},
                now=now,
            )
            triggered_alerts.append(
                {"id": alert.id, "alert_type": alert.alert_type, "severity": alert.severity, "created": created}
            )

        # B. Tank Monitoring
        if payload.tank_high:
            alert, created = self.alert_service.create_or_suppress_alert(
                db=db,
                device_id=payload.device_id,
                alert_type=ALERT_TYPE_TANK_HIGH,
                severity=SEVERITY_WARNING,
                message=f"WARNING: High water tank level reached on device {payload.device_id}.",
                details={"tank_high": True, "flow_lpm": payload.flow_lpm},
                now=now,
            )
            triggered_alerts.append(
                {"id": alert.id, "alert_type": alert.alert_type, "severity": alert.severity, "created": created}
            )

        # D. Sensor Failure / Abnormal Sensor Health
        sensor_fault = payload.sensor_status != "ok" or payload.flow_lpm > self.settings.max_sensor_flow_lpm
        if sensor_fault:
            reason = (
                f"sensor_status='{payload.sensor_status}'"
                if payload.sensor_status != "ok"
                else f"implausible YF-S201 reading ({payload.flow_lpm:.2f} L/min > {self.settings.max_sensor_flow_lpm:.2f} L/min)"
            )
            alert_msg = f"Sensor health failure on {payload.device_id}: {reason}."
            alert, created = self.alert_service.create_or_suppress_alert(
                db=db,
                device_id=payload.device_id,
                alert_type=ALERT_TYPE_SENSOR_FAILURE,
                severity=SEVERITY_CRITICAL if payload.sensor_status != "ok" else SEVERITY_WARNING,
                message=alert_msg,
                details={
                    "sensor_status": payload.sensor_status,
                    "flow_lpm": payload.flow_lpm,
                    "max_sensor_flow_lpm": self.settings.max_sensor_flow_lpm,
                },
                now=now,
            )
            triggered_alerts.append(
                {"id": alert.id, "alert_type": alert.alert_type, "severity": alert.severity, "created": created}
            )
            db.add(
                AnomalyEvent(
                    device_id=payload.device_id,
                    telemetry_id=reading.id,
                    anomaly_type="SENSOR_HEALTH_FAILURE",
                    severity=SEVERITY_CRITICAL if payload.sensor_status != "ok" else SEVERITY_WARNING,
                    detection_method="sensor_health_check",
                    score=payload.flow_lpm,
                    flow_lpm=payload.flow_lpm,
                    rolling_avg_lpm=payload.flow_lpm,
                    baseline_lpm=0.0,
                    description=alert_msg,
                    ml_used=False,
                    created_at=now,
                )
            )
            db.flush()

        # C & Advanced Intelligence: Run modular anomaly detection
        anomaly_result = self.anomaly_service.evaluate_reading(
            db=db,
            telemetry=reading,
            alert_service=self.alert_service,
        )
        triggered_alerts.extend(anomaly_result["alerts"])

        db.commit()
        db.refresh(reading)

        return {
            "id": reading.id,
            "device_id": reading.device_id,
            "flow_lpm": reading.flow_lpm,
            "total_litres": reading.total_litres,
            "leak_a": reading.leak_a,
            "leak_b": reading.leak_b,
            "tank_high": reading.tank_high,
            "sensor_status": reading.sensor_status,
            "uptime_seconds": reading.uptime_seconds,
            "timestamp": reading.timestamp,
            "alerts_triggered": triggered_alerts,
            "anomalies_detected": anomaly_result["anomalies"],
        }

    def get_latest_telemetry(
        self,
        db: Session,
        device_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Return the latest telemetry reading for a specific device or for all devices."""
        if device_id:
            row = db.execute(
                select(Telemetry)
                .where(Telemetry.device_id == device_id)
                .order_by(Telemetry.timestamp.desc(), Telemetry.id.desc())
                .limit(1)
            ).scalar_one_or_none()
            return [self.serialize_telemetry(row)] if row is not None else []

        subq = (
            select(
                Telemetry.device_id,
                func.max(Telemetry.id).label("max_id"),
            )
            .group_by(Telemetry.device_id)
            .subquery()
        )
        rows = (
            db.execute(
                select(Telemetry)
                .join(subq, Telemetry.id == subq.c.max_id)
                .order_by(Telemetry.timestamp.desc())
            )
            .scalars()
            .all()
        )
        return [self.serialize_telemetry(row) for row in rows]

    def get_telemetry_history(
        self,
        db: Session,
        device_id: Optional[str] = None,
        sensor_status: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        """Return paginated telemetry history with optional device and date filters."""
        stmt = select(Telemetry)
        count_stmt = select(func.count(Telemetry.id))

        filters = []
        if device_id:
            filters.append(Telemetry.device_id == device_id)
        if sensor_status:
            filters.append(Telemetry.sensor_status == sensor_status.strip().lower())
        if start_date:
            filters.append(Telemetry.timestamp >= start_date)
        if end_date:
            filters.append(Telemetry.timestamp <= end_date)

        for condition in filters:
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)

        total = int(db.execute(count_stmt).scalar_one() or 0)
        offset = (page - 1) * page_size
        rows = (
            db.execute(
                stmt.order_by(Telemetry.timestamp.desc(), Telemetry.id.desc())
                .offset(offset)
                .limit(page_size)
            )
            .scalars()
            .all()
        )

        return {
            "items": [self.serialize_telemetry(row) for row in rows],
            "pagination": build_pagination_meta(total=total, page=page, page_size=page_size),
        }

    def get_telemetry_statistics(
        self,
        db: Session,
        device_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> dict[str, Any]:
        """Compute flow, volume, and sensor event statistics over telemetry records."""
        stmt = select(Telemetry)
        if device_id:
            stmt = stmt.where(Telemetry.device_id == device_id)
        if start_date:
            stmt = stmt.where(Telemetry.timestamp >= start_date)
        if end_date:
            stmt = stmt.where(Telemetry.timestamp <= end_date)

        rows = db.execute(stmt.order_by(Telemetry.timestamp.asc(), Telemetry.id.asc())).scalars().all()
        if not rows:
            return {
                "device_id": device_id,
                "total_readings": 0,
                "avg_flow_lpm": 0.0,
                "min_flow_lpm": 0.0,
                "max_flow_lpm": 0.0,
                "latest_total_litres": 0.0,
                "estimated_volume_litres": 0.0,
                "leak_a_events": 0,
                "leak_b_events": 0,
                "tank_high_events": 0,
                "sensor_error_readings": 0,
                "first_reading_at": None,
                "last_reading_at": None,
            }

        flows = [r.flow_lpm for r in rows]
        by_device: dict[str, list[Telemetry]] = {}
        for row in rows:
            by_device.setdefault(row.device_id, []).append(row)

        total_consumed = 0.0
        total_latest_litres = 0.0
        for dev_rows in by_device.values():
            usage = self.anomaly_service.analyze_water_consumption(dev_rows)
            total_consumed += usage["estimated_volume_litres"]
            total_latest_litres += usage["latest_total_litres"]

        return {
            "device_id": device_id,
            "total_readings": len(rows),
            "avg_flow_lpm": round_metric(sum(flows) / len(flows)),
            "min_flow_lpm": round_metric(min(flows)),
            "max_flow_lpm": round_metric(max(flows)),
            "latest_total_litres": round_metric(total_latest_litres),
            "estimated_volume_litres": round_metric(total_consumed),
            "leak_a_events": sum(1 for r in rows if r.leak_a),
            "leak_b_events": sum(1 for r in rows if r.leak_b),
            "tank_high_events": sum(1 for r in rows if r.tank_high),
            "sensor_error_readings": sum(1 for r in rows if r.sensor_status != "ok"),
            "first_reading_at": rows[0].timestamp,
            "last_reading_at": rows[-1].timestamp,
        }

    @staticmethod
    def serialize_telemetry(row: Telemetry) -> dict[str, Any]:
        """Serialize a Telemetry ORM object into a dictionary."""
        return {
            "id": row.id,
            "device_id": row.device_id,
            "flow_lpm": row.flow_lpm,
            "total_litres": row.total_litres,
            "leak_a": row.leak_a,
            "leak_b": row.leak_b,
            "tank_high": row.tank_high,
            "sensor_status": row.sensor_status,
            "uptime_seconds": row.uptime_seconds,
            "timestamp": row.timestamp,
        }
