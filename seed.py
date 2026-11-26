from app import create_app
from extensions import db
from models import User, Device, Sensor, Telemetry

app = create_app()
with app.app_context():
    db.create_all()
    if not User.query.first():
        user = User(username="admin", full_name="Administrator", role="admin")
        db.session.add(user)
    if not Device.query.first():
        device = Device(device_code="ESP32-001", name="ESP32 Ruang Server", location="Ruang Server", status="active")
        db.session.add(device)
        db.session.flush()
        temp = Sensor(device_id=device.id, sensor_code="DHT22-TEMP-01", sensor_type="temperature",
                      unit="C", min_threshold=18, max_threshold=30)
        hum = Sensor(device_id=device.id, sensor_code="DHT22-HUM-01", sensor_type="humidity",
                     unit="%", min_threshold=30, max_threshold=70)
        db.session.add_all([temp, hum])
        db.session.flush()
        db.session.add_all([Telemetry(sensor_id=temp.id, value=26.5), Telemetry(sensor_id=hum.id, value=55)])
    db.session.commit()
    print("Seed data berhasil ditambahkan.")
