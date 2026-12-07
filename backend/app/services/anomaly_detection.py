"""Modular anomaly detection service combining statistical rules and optional Isolation Forest."""

import logging
from typing import Any, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models import AnomalyEvent, LabelledObservation, Telemetry
from app.services.alert_service import (
    ALERT_TYPE_ABNORMAL_FLOW,
    SEVERITY_CRITICAL,
    SEVERITY_WARNING,
    AlertService,
)
from app.utils.helpers import round_metric, utc_now

logger = logging.getLogger(__name__)


class AnomalyDetectionService:
    """Performs moving average, statistical, pattern, continuous-flow, and optional ML detection."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._isolation_forest: Optional[IsolationForest] = None
        self._trained_sample_count: int = 0

    def get_ml_status(self, db: Session) -> dict[str, Any]:
        """Report honest availability and training status of the optional Isolation Forest model."""
        labelled_count = int(
            db.execute(select(func.count(LabelledObservation.id))).scalar_one() or 0
        )
        min_required = self.settings.ml_min_training_samples
        trained = self._isolation_forest is not None

        if not self.settings.ml_enabled:
            message = "Optional Isolation Forest ML detection is disabled via configuration; rule-based detection is active."
        elif trained:
            message = (
                f"Isolation Forest model is trained on {self._trained_sample_count} labelled observations "
                "and running alongside rule-based detection."
            )
        elif labelled_count < min_required:
            message = (
                f"ML model unavailable: insufficient labelled training dataset "
                f"({labelled_count}/{min_required} observations). Using deterministic rule-based detection."
            )
        else:
            message = (
                f"Sufficient labelled observations ({labelled_count}/{min_required}) collected; "
                "call model training endpoint to fit Isolation Forest. Using rule-based detection until trained."
            )

        return {
            "enabled": self.settings.ml_enabled,
            "available": bool(self.settings.ml_enabled and trained),
            "trained": trained,
            "model_type": "IsolationForest",
            "labelled_sample_count": labelled_count,
            "min_required_samples": min_required,
            "message": message,
        }

    def record_labelled_observation(
        self,
        db: Session,
        device_id: str,
        flow_lpm: float,
        total_litres: float,
        rolling_avg_lpm: float,
        leak_a: bool,
        leak_b: bool,
        tank_high: bool,
        label: str,
        telemetry_id: Optional[int] = None,
        notes: Optional[str] = None,
    ) -> LabelledObservation:
        """Persist a labelled normal or abnormal observation for future ML model training."""
        observation = LabelledObservation(
            device_id=device_id,
            telemetry_id=telemetry_id,
            flow_lpm=flow_lpm,
            total_litres=total_litres,
            rolling_avg_lpm=rolling_avg_lpm,
            leak_a=leak_a,
            leak_b=leak_b,
            tank_high=tank_high,
            label=label,
            notes=notes,
            created_at=utc_now(),
        )
        db.add(observation)
        db.commit()
        db.refresh(observation)
        return observation

    def label_anomaly_event(
        self,
        db: Session,
        anomaly_id: int,
        label: str,
        notes: Optional[str] = None,
    ) -> Optional[AnomalyEvent]:
        """Attach a human-verified label ('normal' or 'abnormal') to an anomaly event."""
        event = db.execute(
            select(AnomalyEvent).where(AnomalyEvent.id == anomaly_id)
        ).scalar_one_or_none()
        if event is None:
            return None

        event.label = label
        event.labelled_at = utc_now()
        event.label_notes = notes

        linked_telemetry = None
        if event.telemetry_id is not None:
            linked_telemetry = db.execute(
                select(Telemetry).where(Telemetry.id == event.telemetry_id)
            ).scalar_one_or_none()

        obs = LabelledObservation(
            device_id=event.device_id,
            telemetry_id=event.telemetry_id,
            flow_lpm=event.flow_lpm,
            total_litres=linked_telemetry.total_litres if linked_telemetry else 0.0,
            rolling_avg_lpm=event.rolling_avg_lpm,
            leak_a=linked_telemetry.leak_a if linked_telemetry else False,
            leak_b=linked_telemetry.leak_b if linked_telemetry else False,
            tank_high=linked_telemetry.tank_high if linked_telemetry else False,
            label=label,
            notes=notes or f"Labelled from anomaly_event #{event.id}",
            created_at=utc_now(),
        )
        db.add(obs)
        db.commit()
        db.refresh(event)
        return event

    def train_isolation_forest(self, db: Session) -> dict[str, Any]:
        """Train the optional Isolation Forest model only when sufficient labelled data exists."""
        if not self.settings.ml_enabled:
            return {
                "trained": False,
                "reason": "ML detection is disabled in configuration.",
                "sample_count": 0,
                "min_required_samples": self.settings.ml_min_training_samples,
            }

        observations = db.execute(select(LabelledObservation)).scalars().all()
        sample_count = len(observations)
        if sample_count < self.settings.ml_min_training_samples:
            self._isolation_forest = None
            self._trained_sample_count = 0
            return {
                "trained": False,
                "reason": (
                    f"Insufficient labelled observations ({sample_count}/"
                    f"{self.settings.ml_min_training_samples}) to train IsolationForest."
                ),
                "sample_count": sample_count,
                "min_required_samples": self.settings.ml_min_training_samples,
            }

        normal_obs = [obs for obs in observations if obs.label == "normal"]
        training_rows = normal_obs if len(normal_obs) >= self.settings.ml_min_training_samples else observations

        features = np.array(
            [
                [
                    obs.flow_lpm,
                    obs.rolling_avg_lpm,
                    obs.total_litres,
                    float(obs.leak_a),
                    float(obs.leak_b),
                    float(obs.tank_high),
                ]
                for obs in training_rows
            ],
            dtype=float,
        )

        model = IsolationForest(
            n_estimators=100,
            contamination=self.settings.ml_contamination,
            random_state=42,
        )
        model.fit(features)
        self._isolation_forest = model
        self._trained_sample_count = len(training_rows)
        logger.info("Trained IsolationForest on %d labelled observations", len(training_rows))

        return {
            "trained": True,
            "reason": "IsolationForest trained successfully.",
            "sample_count": len(training_rows),
            "total_labelled_count": sample_count,
            "min_required_samples": self.settings.ml_min_training_samples,
        }

    def compute_flow_metrics(self, readings: list[Telemetry]) -> dict[str, Any]:
        """Compute rolling average, median-filtered flow, baseline statistics, and continuous-flow duration."""
        if not readings:
            return {
                "rolling_avg_lpm": 0.0,
                "filtered_flow_lpm": 0.0,
                "baseline_mean_lpm": 0.0,
                "baseline_std_lpm": 0.0,
                "z_score": 0.0,
                "consecutive_high_readings": 0,
                "high_flow_duration_seconds": 0.0,
                "is_isolated_spike": False,
            }

        flows = pd.Series([float(r.flow_lpm) for r in readings], dtype=float)
        rolling_window = min(len(flows), self.settings.rolling_window_size)
        rolling_avg = float(flows.tail(rolling_window).mean())

        noise_window = min(len(flows), self.settings.noise_spike_filter_window)
        filtered_flow = float(flows.tail(noise_window).median())

        # Baseline uses prior readings (excluding the latest reading) so a new anomaly doesn't skew its own baseline
        baseline_series = flows.iloc[:-1] if len(flows) > 1 else flows
        baseline_mean = float(baseline_series.mean())
        baseline_std = float(baseline_series.std(ddof=0)) if len(baseline_series) > 1 else 0.0

        z_score = 0.0
        if len(baseline_series) >= 5 and baseline_std > 0.05:
            z_score = (filtered_flow - baseline_mean) / baseline_std

        threshold = self.settings.abnormal_flow_threshold_lpm
        consecutive_readings: list[Telemetry] = []
        for reading in reversed(readings):
            if reading.flow_lpm >= threshold:
                consecutive_readings.append(reading)
            else:
                break
        consecutive_readings.reverse()

        consecutive_count = len(consecutive_readings)
        server_elapsed = 0.0
        uptime_elapsed = 0.0
        if consecutive_count >= 2:
            first_r = consecutive_readings[0]
            last_r = consecutive_readings[-1]
            server_elapsed = max(0.0, (last_r.timestamp - first_r.timestamp).total_seconds())
            # Only use uptime delta if device didn't reboot mid-window
            if last_r.uptime_seconds >= first_r.uptime_seconds:
                monotonic = all(
                    consecutive_readings[i].uptime_seconds >= consecutive_readings[i - 1].uptime_seconds
                    for i in range(1, consecutive_count)
                )
                if monotonic:
                    uptime_elapsed = float(last_r.uptime_seconds - first_r.uptime_seconds)

        effective_duration = max(server_elapsed, uptime_elapsed)
        latest_flow = float(flows.iloc[-1])
        is_isolated_spike = (
            latest_flow >= threshold
            and filtered_flow < threshold
            and consecutive_count < self.settings.continuous_flow_min_readings
        )

        return {
            "rolling_avg_lpm": round_metric(rolling_avg),
            "filtered_flow_lpm": round_metric(filtered_flow),
            "baseline_mean_lpm": round_metric(baseline_mean),
            "baseline_std_lpm": round_metric(baseline_std),
            "z_score": round_metric(z_score),
            "consecutive_high_readings": consecutive_count,
            "high_flow_duration_seconds": round_metric(effective_duration, 2),
            "uptime_elapsed_seconds": round_metric(uptime_elapsed, 2),
            "server_elapsed_seconds": round_metric(server_elapsed, 2),
            "is_isolated_spike": is_isolated_spike,
        }

    def evaluate_reading(
        self,
        db: Session,
        telemetry: Telemetry,
        alert_service: AlertService,
    ) -> dict[str, Any]:
        """Run multi-stage anomaly detection on a newly stored telemetry reading."""
        window_limit = max(self.settings.baseline_window_size, self.settings.rolling_window_size) + 1
        recent_rows = list(
            db.execute(
                select(Telemetry)
                .where(Telemetry.device_id == telemetry.device_id)
                .order_by(Telemetry.timestamp.desc(), Telemetry.id.desc())
                .limit(window_limit)
            )
            .scalars()
            .all()
        )
        recent_rows.reverse()

        metrics = self.compute_flow_metrics(recent_rows)
        detected_anomalies: list[AnomalyEvent] = []
        triggered_alerts: list[dict[str, Any]] = []

        # If latest reading is an isolated noisy spike suppressed by median filter, do NOT raise alert
        if metrics["is_isolated_spike"]:
            logger.debug(
                "Suppressed isolated noisy flow spike (%.2f L/min) for device %s",
                telemetry.flow_lpm,
                telemetry.device_id,
            )
            return {"metrics": metrics, "anomalies": [], "alerts": []}

        # 1 & 4. Continuous abnormal flow detection (rolling avg + threshold + persistence + noise filter)
        duration_met = (
            metrics["high_flow_duration_seconds"] >= self.settings.continuous_flow_min_duration_seconds
            or (
                metrics["uptime_elapsed_seconds"] == 0.0
                and metrics["server_elapsed_seconds"] < 1.0
                and self.settings.continuous_flow_min_duration_seconds <= 60
            )
        )
        if (
            metrics["consecutive_high_readings"] >= self.settings.continuous_flow_min_readings
            and metrics["rolling_avg_lpm"] >= self.settings.abnormal_flow_threshold_lpm
            and metrics["filtered_flow_lpm"] >= self.settings.abnormal_flow_threshold_lpm
            and duration_met
        ):
            severity = (
                SEVERITY_CRITICAL
                if metrics["rolling_avg_lpm"] >= self.settings.abnormal_flow_threshold_lpm * 2.0
                else SEVERITY_WARNING
            )
            description = (
                f"Continuous abnormal water flow detected on {telemetry.device_id}: "
                f"rolling avg {metrics['rolling_avg_lpm']:.2f} L/min across "
                f"{metrics['consecutive_high_readings']} consecutive readings "
                f"(baseline {metrics['baseline_mean_lpm']:.2f} L/min, "
                f"threshold {self.settings.abnormal_flow_threshold_lpm:.2f} L/min)."
            )
            anomaly = self._record_anomaly(
                db=db,
                telemetry=telemetry,
                anomaly_type="CONTINUOUS_ABNORMAL_FLOW",
                severity=severity,
                detection_method="continuous_flow_rolling_average",
                score=metrics["rolling_avg_lpm"],
                metrics=metrics,
                description=description,
                ml_used=False,
            )
            detected_anomalies.append(anomaly)

            alert, created = alert_service.create_or_suppress_alert(
                db=db,
                device_id=telemetry.device_id,
                alert_type=ALERT_TYPE_ABNORMAL_FLOW,
                severity=severity,
                message=description,
                details={
                    "rolling_avg_lpm": metrics["rolling_avg_lpm"],
                    "filtered_flow_lpm": metrics["filtered_flow_lpm"],
                    "baseline_mean_lpm": metrics["baseline_mean_lpm"],
                    "consecutive_high_readings": metrics["consecutive_high_readings"],
                    "duration_seconds": metrics["high_flow_duration_seconds"],
                },
                now=telemetry.timestamp,
            )
            triggered_alerts.append(
                {
                    "id": alert.id,
                    "alert_type": alert.alert_type,
                    "severity": alert.severity,
                    "created": created,
                }
            )

        # 2. Statistical threshold deviation (Z-score on noise-filtered flow)
        if (
            metrics["z_score"] >= self.settings.statistical_z_threshold
            and metrics["filtered_flow_lpm"] > 0.5
        ):
            stat_desc = (
                f"Statistical flow deviation on {telemetry.device_id}: filtered flow "
                f"{metrics['filtered_flow_lpm']:.2f} L/min is {metrics['z_score']:.2f} std devs "
                f"above baseline ({metrics['baseline_mean_lpm']:.2f} L/min)."
            )
            detected_anomalies.append(
                self._record_anomaly(
                    db=db,
                    telemetry=telemetry,
                    anomaly_type="STATISTICAL_FLOW_SPIKE",
                    severity=SEVERITY_WARNING,
                    detection_method="statistical_z_score",
                    score=metrics["z_score"],
                    metrics=metrics,
                    description=stat_desc,
                    ml_used=False,
                )
            )

        # 3. Flow pattern analysis (active flow coinciding with physical leak probe trigger)
        if (telemetry.leak_a or telemetry.leak_b) and telemetry.flow_lpm > 0.0:
            pattern_desc = (
                f"Critical flow-with-leak pattern on {telemetry.device_id}: active flow "
                f"({telemetry.flow_lpm:.2f} L/min) while leak probe triggered "
                f"(leak_a={telemetry.leak_a}, leak_b={telemetry.leak_b})."
            )
            detected_anomalies.append(
                self._record_anomaly(
                    db=db,
                    telemetry=telemetry,
                    anomaly_type="FLOW_WITH_LEAK_PATTERN",
                    severity=SEVERITY_CRITICAL,
                    detection_method="flow_pattern_analysis",
                    score=telemetry.flow_lpm,
                    metrics=metrics,
                    description=pattern_desc,
                    ml_used=False,
                )
            )

        # 6. Optional Isolation Forest scoring (only if explicitly trained)
        if self.settings.ml_enabled and self._isolation_forest is not None:
            feature_vec = np.array(
                [
                    [
                        telemetry.flow_lpm,
                        metrics["rolling_avg_lpm"],
                        telemetry.total_litres,
                        float(telemetry.leak_a),
                        float(telemetry.leak_b),
                        float(telemetry.tank_high),
                    ]
                ],
                dtype=float,
            )
            prediction = int(self._isolation_forest.predict(feature_vec)[0])
            raw_score = float(-self._isolation_forest.score_samples(feature_vec)[0])
            if prediction == -1:
                detected_anomalies.append(
                    self._record_anomaly(
                        db=db,
                        telemetry=telemetry,
                        anomaly_type="ML_ISOLATION_FOREST_OUTLIER",
                        severity=SEVERITY_WARNING,
                        detection_method="isolation_forest",
                        score=round_metric(raw_score),
                        metrics=metrics,
                        description=(
                            f"Isolation Forest flagged multivariate outlier on {telemetry.device_id} "
                            f"(flow={telemetry.flow_lpm:.2f} L/min, anomaly_score={raw_score:.4f})."
                        ),
                        ml_used=True,
                    )
                )

        return {
            "metrics": metrics,
            "anomalies": [self.serialize_anomaly(a) for a in detected_anomalies],
            "alerts": triggered_alerts,
        }

    def analyze_water_consumption(self, readings: list[Telemetry]) -> dict[str, Any]:
        """Compute true consumed litres across readings, safely handling ESP32 counter resets."""
        if not readings:
            return {
                "estimated_volume_litres": 0.0,
                "latest_total_litres": 0.0,
                "counter_resets_detected": 0,
            }

        ordered = sorted(readings, key=lambda r: (r.timestamp, r.id))
        consumed = 0.0
        resets = 0
        prev_total: Optional[float] = None
        for row in ordered:
            current_total = float(row.total_litres)
            if prev_total is None:
                prev_total = current_total
                continue
            if current_total >= prev_total:
                consumed += current_total - prev_total
            else:
                # ESP32 rebooted and reset total_litres counter
                resets += 1
                consumed += current_total
            prev_total = current_total

        return {
            "estimated_volume_litres": round_metric(consumed),
            "latest_total_litres": round_metric(ordered[-1].total_litres),
            "counter_resets_detected": resets,
        }

    def _record_anomaly(
        self,
        db: Session,
        telemetry: Telemetry,
        anomaly_type: str,
        severity: str,
        detection_method: str,
        score: float,
        metrics: dict[str, Any],
        description: str,
        ml_used: bool,
    ) -> AnomalyEvent:
        event = AnomalyEvent(
            device_id=telemetry.device_id,
            telemetry_id=telemetry.id,
            anomaly_type=anomaly_type,
            severity=severity,
            detection_method=detection_method,
            score=round_metric(score),
            flow_lpm=telemetry.flow_lpm,
            rolling_avg_lpm=metrics["rolling_avg_lpm"],
            baseline_lpm=metrics["baseline_mean_lpm"],
            description=description,
            ml_used=ml_used,
            created_at=telemetry.timestamp,
        )
        db.add(event)
        db.flush()
        return event

    @staticmethod
    def serialize_anomaly(event: AnomalyEvent) -> dict[str, Any]:
        """Convert AnomalyEvent ORM row into API response dictionary."""
        return {
            "id": event.id,
            "device_id": event.device_id,
            "telemetry_id": event.telemetry_id,
            "anomaly_type": event.anomaly_type,
            "severity": event.severity,
            "detection_method": event.detection_method,
            "score": event.score,
            "flow_lpm": event.flow_lpm,
            "rolling_avg_lpm": event.rolling_avg_lpm,
            "baseline_lpm": event.baseline_lpm,
            "description": event.description,
            "ml_used": event.ml_used,
            "label": event.label,
            "labelled_at": event.labelled_at,
            "label_notes": event.label_notes,
            "created_at": event.created_at,
        }
