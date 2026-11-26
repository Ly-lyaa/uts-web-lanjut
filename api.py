from flask import Blueprint, jsonify, request, current_app
from sqlalchemy import asc, desc
from extensions import db
from models import User, Device, Sensor, Telemetry, Alert, MaintenanceLog
from utils import error, paginate_query, parse_datetime

api = Blueprint("api", __name__)

def protected():
    supplied = request.headers.get("X-API-Key", "")
    expected = current_app.config["API_KEY"]
    return bool(expected) and supplied == expected

@api.before_request
def api_key_guard():
    if request.endpoint == "api.health":
        return None
    if not protected():
        return error("API key tidak valid atau tidak disertakan", 401)

def ok(data, status=200):
    return jsonify({"success": True, "data": data}), status

def device_json(x):
    return {"id": x.id, "device_code": x.device_code, "name": x.name,
            "location": x.location, "status": x.status,
            "created_at": x.created_at.isoformat()}

def sensor_json(x):
    return {"id": x.id, "device_id": x.device_id, "sensor_code": x.sensor_code,
            "sensor_type": x.sensor_type, "unit": x.unit,
            "min_threshold": x.min_threshold, "max_threshold": x.max_threshold}

def telemetry_json(x):
    return {"id": x.id, "sensor_id": x.sensor_id, "value": x.value,
            "recorded_at": x.recorded_at.isoformat()}

def alert_json(x):
    return {"id": x.id, "telemetry_id": x.telemetry_id, "severity": x.severity,
            "message": x.message, "status": x.status, "created_at": x.created_at.isoformat()}

def maintenance_json(x):
    return {"id": x.id, "device_id": x.device_id, "user_id": x.user_id,
            "activity": x.activity, "notes": x.notes,
            "performed_at": x.performed_at.isoformat()}

def required(data, fields):
    missing = [f for f in fields if data.get(f) in (None, "")]
    if missing:
        raise ValueError("Field wajib belum diisi: " + ", ".join(missing))

def commit_or_error():
    try:
        db.session.commit()
        return None
    except Exception:
        db.session.rollback()
        return error("Operasi database gagal. Periksa duplikasi atau relasi data.", 409)

@api.get("/health")
def health():
    return ok({"status": "running", "service": "IoT Device Monitoring API"})

# USERS
@api.post("/users")
def create_user():
    data = request.get_json(silent=True) or {}
    try:
        required(data, ["username", "full_name"])
        if data.get("role", "technician") not in ["admin", "technician"]:
            raise ValueError("role hanya boleh admin atau technician")
        x = User(username=data["username"].strip(), full_name=data["full_name"].strip(),
                 role=data.get("role", "technician"))
        db.session.add(x)
        result = commit_or_error()
        if result: return result
        return ok({"id": x.id, "username": x.username, "full_name": x.full_name, "role": x.role}, 201)
    except ValueError as e: return error(str(e))

# DEVICES CRUD + search/filter/sort/pagination
@api.get("/devices")
def list_devices():
    q = Device.query
    search = request.args.get("search")
    status = request.args.get("status")
    if search: q = q.filter(db.or_(Device.name.ilike(f"%{search}%"), Device.device_code.ilike(f"%{search}%"), Device.location.ilike(f"%{search}%")))
    if status: q = q.filter_by(status=status)
    sort = request.args.get("sort", "created_at")
    direction = request.args.get("order", "desc")
    if sort not in {"name", "device_code", "created_at", "status"} or direction not in {"asc", "desc"}:
        return error("Parameter sorting tidak valid")
    q = q.order_by((asc if direction == "asc" else desc)(getattr(Device, sort)))
    try: page, meta = paginate_query(q)
    except ValueError as e: return error(str(e))
    return jsonify({"success": True, "data": [device_json(x) for x in page.items], "pagination": meta})

@api.post("/devices")
def create_device():
    data = request.get_json(silent=True) or {}
    try:
        required(data, ["device_code", "name", "location"])
        if data.get("status", "active") not in ["active", "inactive", "maintenance"]:
            raise ValueError("status tidak valid")
        x = Device(device_code=data["device_code"].strip(), name=data["name"].strip(),
                   location=data["location"].strip(), status=data.get("status", "active"))
        db.session.add(x); result = commit_or_error()
        if result: return result
        return ok(device_json(x), 201)
    except ValueError as e: return error(str(e))

@api.get("/devices/<int:item_id>")
def get_device(item_id):
    x = db.session.get(Device, item_id)
    return ok(device_json(x)) if x else error("Perangkat tidak ditemukan", 404)

@api.put("/devices/<int:item_id>")
def update_device(item_id):
    x = db.session.get(Device, item_id)
    if not x: return error("Perangkat tidak ditemukan", 404)
    data = request.get_json(silent=True) or {}
    for field in ["device_code", "name", "location", "status"]:
        if field in data: setattr(x, field, data[field])
    if x.status not in ["active", "inactive", "maintenance"]: return error("status tidak valid")
    result = commit_or_error()
    return result or ok(device_json(x))

@api.delete("/devices/<int:item_id>")
def delete_device(item_id):
    x = db.session.get(Device, item_id)
    if not x: return error("Perangkat tidak ditemukan", 404)
    db.session.delete(x); result = commit_or_error()
    return result or ("", 204)

# SENSORS
@api.get("/sensors")
def list_sensors():
    q = Sensor.query
    if request.args.get("device_id"):
        try: q = q.filter_by(device_id=int(request.args["device_id"]))
        except ValueError: return error("device_id harus angka")
    if request.args.get("sensor_type"): q = q.filter_by(sensor_type=request.args["sensor_type"])
    try: page, meta = paginate_query(q.order_by(Sensor.id.desc()))
    except ValueError as e: return error(str(e))
    return jsonify({"success": True, "data": [sensor_json(x) for x in page.items], "pagination": meta})

@api.post("/sensors")
def create_sensor():
    data = request.get_json(silent=True) or {}
    try:
        required(data, ["device_id", "sensor_code", "sensor_type", "unit"])
        if data["sensor_type"] not in ["temperature", "humidity", "other"]:
            raise ValueError("sensor_type harus temperature, humidity, atau other")
        if not db.session.get(Device, int(data["device_id"])): return error("device_id tidak ditemukan", 404)
        low, high = data.get("min_threshold"), data.get("max_threshold")
        if low is not None and high is not None and float(low) >= float(high):
            raise ValueError("min_threshold harus lebih kecil dari max_threshold")
        x = Sensor(device_id=int(data["device_id"]), sensor_code=data["sensor_code"],
                   sensor_type=data["sensor_type"], unit=data["unit"],
                   min_threshold=low, max_threshold=high)
        db.session.add(x); result = commit_or_error()
        if result: return result
        return ok(sensor_json(x), 201)
    except (ValueError, TypeError) as e: return error(str(e))

@api.get("/sensors/<int:item_id>")
def get_sensor(item_id):
    x = db.session.get(Sensor, item_id)
    return ok(sensor_json(x)) if x else error("Sensor tidak ditemukan", 404)

@api.put("/sensors/<int:item_id>")
def update_sensor(item_id):
    x = db.session.get(Sensor, item_id)
    if not x: return error("Sensor tidak ditemukan", 404)
    data = request.get_json(silent=True) or {}
    for f in ["sensor_code", "sensor_type", "unit", "min_threshold", "max_threshold"]:
        if f in data: setattr(x, f, data[f])
    if x.min_threshold is not None and x.max_threshold is not None and x.min_threshold >= x.max_threshold:
        return error("min_threshold harus lebih kecil dari max_threshold")
    result = commit_or_error()
    return result or ok(sensor_json(x))

@api.delete("/sensors/<int:item_id>")
def delete_sensor(item_id):
    x = db.session.get(Sensor, item_id)
    if not x: return error("Sensor tidak ditemukan", 404)
    db.session.delete(x); result = commit_or_error()
    return result or ("", 204)

# TELEMETRY: create reading automatically evaluates thresholds and creates alert
@api.get("/telemetry")
def list_telemetry():
    q = Telemetry.query
    if request.args.get("sensor_id"):
        try: q = q.filter_by(sensor_id=int(request.args["sensor_id"]))
        except ValueError: return error("sensor_id harus angka")
    try: page, meta = paginate_query(q.order_by(Telemetry.recorded_at.desc()))
    except ValueError as e: return error(str(e))
    return jsonify({"success": True, "data": [telemetry_json(x) for x in page.items], "pagination": meta})

@api.post("/telemetry")
def create_telemetry():
    data = request.get_json(silent=True) or {}
    try:
        required(data, ["sensor_id", "value"])
        sensor = db.session.get(Sensor, int(data["sensor_id"]))
        if not sensor: return error("sensor_id tidak ditemukan", 404)
        value = float(data["value"])
        recorded_at = parse_datetime(data.get("recorded_at")) or None
        x = Telemetry(sensor_id=sensor.id, value=value, recorded_at=recorded_at) if recorded_at else Telemetry(sensor_id=sensor.id, value=value)
        db.session.add(x); db.session.flush()
        if sensor.min_threshold is not None and value < sensor.min_threshold:
            db.session.add(Alert(telemetry_id=x.id, severity="warning", message=f"{sensor.sensor_type} di bawah batas minimum: {value} {sensor.unit}"))
        elif sensor.max_threshold is not None and value > sensor.max_threshold:
            db.session.add(Alert(telemetry_id=x.id, severity="critical", message=f"{sensor.sensor_type} melewati batas maksimum: {value} {sensor.unit}"))
        result = commit_or_error()
        if result: return result
        return ok(telemetry_json(x), 201)
    except (ValueError, TypeError) as e: return error(str(e))

@api.get("/telemetry/<int:item_id>")
def get_telemetry(item_id):
    x = db.session.get(Telemetry, item_id)
    return ok(telemetry_json(x)) if x else error("Data telemetri tidak ditemukan", 404)

@api.delete("/telemetry/<int:item_id>")
def delete_telemetry(item_id):
    x = db.session.get(Telemetry, item_id)
    if not x: return error("Data telemetri tidak ditemukan", 404)
    db.session.delete(x); result = commit_or_error()
    return result or ("", 204)

# ALERTS
@api.get("/alerts")
def list_alerts():
    q = Alert.query
    if request.args.get("status"): q = q.filter_by(status=request.args["status"])
    if request.args.get("severity"): q = q.filter_by(severity=request.args["severity"])
    try: page, meta = paginate_query(q.order_by(Alert.created_at.desc()))
    except ValueError as e: return error(str(e))
    return jsonify({"success": True, "data": [alert_json(x) for x in page.items], "pagination": meta})

@api.patch("/alerts/<int:item_id>")
def update_alert(item_id):
    x = db.session.get(Alert, item_id)
    if not x: return error("Alert tidak ditemukan", 404)
    data = request.get_json(silent=True) or {}
    status = data.get("status")
    if status not in ["open", "acknowledged", "resolved"]:
        return error("status harus open, acknowledged, atau resolved")
    x.status = status; result = commit_or_error()
    return result or ok(alert_json(x))

# MAINTENANCE LOGS
@api.get("/maintenance-logs")
def list_maintenance():
    q = MaintenanceLog.query
    if request.args.get("device_id"):
        try: q = q.filter_by(device_id=int(request.args["device_id"]))
        except ValueError: return error("device_id harus angka")
    try: page, meta = paginate_query(q.order_by(MaintenanceLog.performed_at.desc()))
    except ValueError as e: return error(str(e))
    return jsonify({"success": True, "data": [maintenance_json(x) for x in page.items], "pagination": meta})

@api.post("/maintenance-logs")
def create_maintenance():
    data = request.get_json(silent=True) or {}
    try:
        required(data, ["device_id", "user_id", "activity"])
        if not db.session.get(Device, int(data["device_id"])): return error("device_id tidak ditemukan", 404)
        if not db.session.get(User, int(data["user_id"])): return error("user_id tidak ditemukan", 404)
        x = MaintenanceLog(device_id=int(data["device_id"]), user_id=int(data["user_id"]),
                           activity=data["activity"], notes=data.get("notes"))
        db.session.add(x); result = commit_or_error()
        if result: return result
        return ok(maintenance_json(x), 201)
    except (ValueError, TypeError) as e: return error(str(e))
