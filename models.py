from datetime import datetime, timezone
from extensions import db

def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="technician")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    maintenance_logs = db.relationship("MaintenanceLog", back_populates="user")

class Device(db.Model):
    __tablename__ = "devices"
    id = db.Column(db.Integer, primary_key=True)
    device_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    location = db.Column(db.String(160), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="active")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    sensors = db.relationship("Sensor", back_populates="device", cascade="all, delete-orphan")
    maintenance_logs = db.relationship("MaintenanceLog", back_populates="device", cascade="all, delete-orphan")

class Sensor(db.Model):
    __tablename__ = "sensors"
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.Integer, db.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    sensor_code = db.Column(db.String(50), unique=True, nullable=False)
    sensor_type = db.Column(db.String(40), nullable=False)  # temperature / humidity
    unit = db.Column(db.String(15), nullable=False)
    min_threshold = db.Column(db.Float)
    max_threshold = db.Column(db.Float)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    device = db.relationship("Device", back_populates="sensors")
    telemetry = db.relationship("Telemetry", back_populates="sensor", cascade="all, delete-orphan")

class Telemetry(db.Model):
    __tablename__ = "telemetry"
    id = db.Column(db.Integer, primary_key=True)
    sensor_id = db.Column(db.Integer, db.ForeignKey("sensors.id", ondelete="CASCADE"), nullable=False, index=True)
    value = db.Column(db.Float, nullable=False)
    recorded_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)
    sensor = db.relationship("Sensor", back_populates="telemetry")
    alerts = db.relationship("Alert", back_populates="telemetry", cascade="all, delete-orphan")

class Alert(db.Model):
    __tablename__ = "alerts"
    id = db.Column(db.Integer, primary_key=True)
    telemetry_id = db.Column(db.Integer, db.ForeignKey("telemetry.id", ondelete="CASCADE"), nullable=False, index=True)
    severity = db.Column(db.String(20), nullable=False, default="warning")
    message = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="open")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    telemetry = db.relationship("Telemetry", back_populates="alerts")

class MaintenanceLog(db.Model):
    __tablename__ = "maintenance_logs"
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.Integer, db.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    activity = db.Column(db.String(255), nullable=False)
    notes = db.Column(db.Text)
    performed_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    device = db.relationship("Device", back_populates="maintenance_logs")
    user = db.relationship("User", back_populates="maintenance_logs")
