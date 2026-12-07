"""SQLAlchemy ORM models for AquaShield Lite."""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, UTCDateTime


def utc_now() -> datetime:
    """Return current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Device(Base):
    """Registered IoT ESP32 device and its connectivity state."""

    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    location: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_online: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    last_seen_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utc_now, index=True
    )
    last_uptime_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_sensor_status: Mapped[str] = mapped_column(String(32), nullable=False, default="ok")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    telemetry_records: Mapped[list["Telemetry"]] = relationship(
        back_populates="device", cascade="all, delete-orphan"
    )
    alerts: Mapped[list["Alert"]] = relationship(
        back_populates="device", cascade="all, delete-orphan"
    )
    anomaly_events: Mapped[list["AnomalyEvent"]] = relationship(
        back_populates="device", cascade="all, delete-orphan"
    )


class Telemetry(Base):
    """Individual telemetry reading transmitted by an ESP32 node."""

    __tablename__ = "telemetry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("devices.device_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    flow_lpm: Mapped[float] = mapped_column(Float, nullable=False)
    total_litres: Mapped[float] = mapped_column(Float, nullable=False)
    leak_a: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    leak_b: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tank_high: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sensor_status: Mapped[str] = mapped_column(String(32), nullable=False, default="ok")
    uptime_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utc_now, index=True
    )

    device: Mapped["Device"] = relationship(back_populates="telemetry_records")

    __table_args__ = (
        Index("ix_telemetry_device_timestamp", "device_id", "timestamp"),
    )


class Alert(Base):
    """System alerts generated from hardware leaks, tank state, flow anomalies, or connectivity."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("devices.device_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alert_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    acknowledgement_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utc_now, index=True
    )
    last_triggered_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utc_now, index=True
    )

    device: Mapped["Device"] = relationship(back_populates="alerts")

    __table_args__ = (
        Index("ix_alerts_device_type_ack", "device_id", "alert_type", "acknowledged"),
        Index("ix_alerts_device_created", "device_id", "created_at"),
    )


class AnomalyEvent(Base):
    """Recorded flow/sensor anomaly event with optional human label for ML training."""

    __tablename__ = "anomaly_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("devices.device_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    telemetry_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("telemetry.id", ondelete="SET NULL"), nullable=True
    )
    anomaly_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="warning")
    detection_method: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    flow_lpm: Mapped[float] = mapped_column(Float, nullable=False)
    rolling_avg_lpm: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    baseline_lpm: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    ml_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    label: Mapped[str | None] = mapped_column(String(24), nullable=True, index=True)
    labelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    label_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utc_now, index=True
    )

    device: Mapped["Device"] = relationship(back_populates="anomaly_events")

    __table_args__ = (
        Index("ix_anomaly_events_device_created", "device_id", "created_at"),
    )


class LabelledObservation(Base):
    """Curated normal and abnormal feature observations for future ML training."""

    __tablename__ = "labelled_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    telemetry_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("telemetry.id", ondelete="SET NULL"), nullable=True
    )
    flow_lpm: Mapped[float] = mapped_column(Float, nullable=False)
    total_litres: Mapped[float] = mapped_column(Float, nullable=False)
    rolling_avg_lpm: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    leak_a: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    leak_b: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tank_high: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    label: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utc_now, index=True
    )

    __table_args__ = (
        Index("ix_labelled_obs_device_label", "device_id", "label"),
    )


class User(Base):
    """Registered dashboard user account for AquaShield Lite."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="operator")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

