"""Analytics service providing summaries, flow time-series, usage breakdowns, and anomaly queries."""

from datetime import datetime
from typing import Any, Optional

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models import AnomalyEvent, Device, Telemetry
from app.services.alert_service import AlertService
from app.services.anomaly_detection import AnomalyDetectionService
from app.services.telemetry_service import TelemetryService
from app.utils.helpers import build_pagination_meta, round_metric, to_iso_utc


class AnalyticsService:
    """Aggregates historical telemetry, water usage, alert state, and anomaly analytics."""

    def __init__(
        self,
        telemetry_service: Optional[TelemetryService] = None,
        alert_service: Optional[AlertService] = None,
        anomaly_service: Optional[AnomalyDetectionService] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.alert_service = alert_service or AlertService(self.settings)
        self.anomaly_service = anomaly_service or AnomalyDetectionService(self.settings)
        self.telemetry_service = telemetry_service or TelemetryService(
            alert_service=self.alert_service,
            anomaly_service=self.anomaly_service,
            settings=self.settings,
        )

    def get_summary(
        self,
        db: Session,
        device_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> dict[str, Any]:
        """Return high-level system analytics summary including ML readiness and device status."""
        self.alert_service.check_disconnected_devices(db)

        telemetry_stats = self.telemetry_service.get_telemetry_statistics(
            db=db,
            device_id=device_id,
            start_date=start_date,
            end_date=end_date,
        )
        alert_stats = self.alert_service.get_alert_statistics(db=db, device_id=device_id)

        anomaly_stmt = select(func.count(AnomalyEvent.id))
        if device_id:
            anomaly_stmt = anomaly_stmt.where(AnomalyEvent.device_id == device_id)
        if start_date:
            anomaly_stmt = anomaly_stmt.where(AnomalyEvent.created_at >= start_date)
        if end_date:
            anomaly_stmt = anomaly_stmt.where(AnomalyEvent.created_at <= end_date)
        total_anomalies = int(db.execute(anomaly_stmt).scalar_one() or 0)

        device_stmt = select(Device)
        if device_id:
            device_stmt = device_stmt.where(Device.device_id == device_id)
        devices = db.execute(device_stmt).scalars().all()

        return {
            "telemetry": telemetry_stats,
            "alerts": alert_stats,
            "anomalies": {
                "total_anomalies": total_anomalies,
            },
            "devices": {
                "total_devices": len(devices),
                "online_devices": sum(1 for d in devices if d.is_online),
                "offline_devices": sum(1 for d in devices if not d.is_online),
            },
            "ml_status": self.anomaly_service.get_ml_status(db),
        }

    def get_flow_series(
        self,
        db: Session,
        device_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 200,
    ) -> dict[str, Any]:
        """Return ordered flow rate time-series enriched with rolling averages and noise filtering."""
        stmt = select(Telemetry)
        if device_id:
            stmt = stmt.where(Telemetry.device_id == device_id)
        if start_date:
            stmt = stmt.where(Telemetry.timestamp >= start_date)
        if end_date:
            stmt = stmt.where(Telemetry.timestamp <= end_date)

        rows = list(
            db.execute(
                stmt.order_by(Telemetry.timestamp.desc(), Telemetry.id.desc()).limit(limit)
            )
            .scalars()
            .all()
        )
        rows.reverse()

        if not rows:
            return {
                "device_id": device_id,
                "count": 0,
                "rolling_window_size": self.settings.rolling_window_size,
                "threshold_lpm": self.settings.abnormal_flow_threshold_lpm,
                "series": [],
            }

        df = pd.DataFrame(
            [
                {
                    "id": r.id,
                    "device_id": r.device_id,
                    "timestamp": to_iso_utc(r.timestamp),
                    "flow_lpm": float(r.flow_lpm),
                    "total_litres": float(r.total_litres),
                    "leak_a": r.leak_a,
                    "leak_b": r.leak_b,
                    "tank_high": r.tank_high,
                    "sensor_status": r.sensor_status,
                }
                for r in rows
            ]
        )
        df["rolling_avg_lpm"] = (
            df["flow_lpm"]
            .rolling(window=self.settings.rolling_window_size, min_periods=1)
            .mean()
            .round(4)
        )
        df["filtered_flow_lpm"] = (
            df["flow_lpm"]
            .rolling(window=self.settings.noise_spike_filter_window, min_periods=1)
            .median()
            .round(4)
        )

        return {
            "device_id": device_id,
            "count": len(df),
            "rolling_window_size": self.settings.rolling_window_size,
            "threshold_lpm": self.settings.abnormal_flow_threshold_lpm,
            "series": df.to_dict(orient="records"),
        }

    def get_water_usage(
        self,
        db: Session,
        device_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        granularity: str = "hour",
    ) -> dict[str, Any]:
        """Compute historical water consumption grouped by hour or day, handling counter resets."""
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
                "granularity": granularity,
                "total_consumed_litres": 0.0,
                "latest_total_litres": 0.0,
                "counter_resets_detected": 0,
                "buckets": [],
            }

        by_device: dict[str, list[Telemetry]] = {}
        for row in rows:
            by_device.setdefault(row.device_id, []).append(row)

        total_consumed = 0.0
        latest_total = 0.0
        resets_total = 0
        delta_records: list[dict[str, Any]] = []

        for dev_rows in by_device.values():
            usage = self.anomaly_service.analyze_water_consumption(dev_rows)
            total_consumed += usage["estimated_volume_litres"]
            latest_total += usage["latest_total_litres"]
            resets_total += usage["counter_resets_detected"]

            prev_val: Optional[float] = None
            for row in dev_rows:
                curr = float(row.total_litres)
                if prev_val is None:
                    delta = 0.0
                elif curr >= prev_val:
                    delta = curr - prev_val
                else:
                    delta = curr
                prev_val = curr
                delta_records.append(
                    {
                        "timestamp": row.timestamp,
                        "flow_lpm": float(row.flow_lpm),
                        "consumed_litres": delta,
                    }
                )

        df = pd.DataFrame(delta_records)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        freq = "1h" if granularity == "hour" else "1D"
        df["bucket"] = df["timestamp"].dt.floor(freq)

        grouped = (
            df.groupby("bucket", as_index=False)
            .agg(
                consumed_litres=("consumed_litres", "sum"),
                avg_flow_lpm=("flow_lpm", "mean"),
                peak_flow_lpm=("flow_lpm", "max"),
                readings=("flow_lpm", "count"),
            )
            .sort_values("bucket")
        )

        buckets = [
            {
                "period_start": row["bucket"].isoformat().replace("+00:00", "Z"),
                "consumed_litres": round_metric(row["consumed_litres"]),
                "avg_flow_lpm": round_metric(row["avg_flow_lpm"]),
                "peak_flow_lpm": round_metric(row["peak_flow_lpm"]),
                "readings": int(row["readings"]),
            }
            for _, row in grouped.iterrows()
        ]

        return {
            "device_id": device_id,
            "granularity": granularity,
            "total_consumed_litres": round_metric(total_consumed),
            "latest_total_litres": round_metric(latest_total),
            "counter_resets_detected": resets_total,
            "buckets": buckets,
        }

    def get_anomalies(
        self,
        db: Session,
        device_id: Optional[str] = None,
        anomaly_type: Optional[str] = None,
        detection_method: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        """Return paginated anomaly events together with ML model readiness status."""
        stmt = select(AnomalyEvent)
        count_stmt = select(func.count(AnomalyEvent.id))

        filters = []
        if device_id:
            filters.append(AnomalyEvent.device_id == device_id)
        if anomaly_type:
            filters.append(AnomalyEvent.anomaly_type == anomaly_type.upper())
        if detection_method:
            filters.append(AnomalyEvent.detection_method == detection_method)
        if start_date:
            filters.append(AnomalyEvent.created_at >= start_date)
        if end_date:
            filters.append(AnomalyEvent.created_at <= end_date)

        for condition in filters:
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)

        total = int(db.execute(count_stmt).scalar_one() or 0)
        offset = (page - 1) * page_size
        rows = (
            db.execute(
                stmt.order_by(AnomalyEvent.created_at.desc(), AnomalyEvent.id.desc())
                .offset(offset)
                .limit(page_size)
            )
            .scalars()
            .all()
        )

        return {
            "items": [self.anomaly_service.serialize_anomaly(row) for row in rows],
            "pagination": build_pagination_meta(total=total, page=page, page_size=page_size),
            "ml_status": self.anomaly_service.get_ml_status(db),
        }
