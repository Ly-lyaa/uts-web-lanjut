def test_health_without_api_key(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json["data"]["status"] == "running"

def test_create_device_success(client, headers):
    response = client.post("/api/devices", headers=headers, json={
        "device_code": "ESP32-TEST", "name": "Sensor Lab", "location": "Laboratorium"
    })
    assert response.status_code == 201
    assert response.json["data"]["device_code"] == "ESP32-TEST"

def test_create_device_validation_error(client, headers):
    response = client.post("/api/devices", headers=headers, json={
        "device_code": "ESP32-TEST"
    })
    assert response.status_code == 400
    assert response.json["success"] is False

def test_api_key_required(client):
    response = client.get("/api/devices")
    assert response.status_code == 401
