# IoT Device Monitoring API

MVP REST API untuk mengelola perangkat IoT, sensor, data telemetri, alert otomatis, pengguna, dan riwayat pemeliharaan.

## 1. Masalah, pengguna, dan fitur
Masalah: data dari perangkat IoT tersebar dan sulit dipantau; teknisi membutuhkan tempat terpusat untuk mengelola perangkat, sensor, pembacaan sensor, dan tindak lanjut gangguan.

Pengguna:
- Admin: mendaftarkan perangkat, sensor, dan pengguna.
- Teknisi: membaca data, memeriksa alert, dan mencatat pemeliharaan.
- Perangkat IoT: mengirim telemetri ke endpoint API.

Fitur:
- CRUD perangkat dan sensor.
- Menerima, membaca, dan menghapus telemetri.
- Membuat alert otomatis jika nilai di luar ambang sensor.
- Mengubah status alert.
- Mencatat pemeliharaan.
- Search, filter, sorting, pagination pada daftar perangkat; filter/pagination pada daftar lainnya.

Batasan MVP:
- Belum ada dashboard web atau notifikasi WhatsApp/email.
- Autentikasi menggunakan satu API key bersama, bukan manajemen token per pengguna.
- SQLite ditujukan untuk pengembangan/demo; produksi sebaiknya PostgreSQL.
- Tidak ada MQTT broker; perangkat mengirim HTTP POST langsung.
- Belum ada enkripsi payload end-to-end atau role-based authorization per endpoint.

## 2. ERD dan relasi

```mermaid
erDiagram
    USERS ||--o{ MAINTENANCE_LOGS : performs
    DEVICES ||--o{ SENSORS : has
    DEVICES ||--o{ MAINTENANCE_LOGS : receives
    SENSORS ||--o{ TELEMETRY : produces
    TELEMETRY ||--o{ ALERTS : triggers

    USERS {
      int id PK
      string username UK
      string full_name
      string role
      datetime created_at
    }
    DEVICES {
      int id PK
      string device_code UK
      string name
      string location
      string status
      datetime created_at
    }
    SENSORS {
      int id PK
      int device_id FK
      string sensor_code UK
      string sensor_type
      string unit
      float min_threshold
      float max_threshold
    }
    TELEMETRY {
      int id PK
      int sensor_id FK
      float value
      datetime recorded_at
    }
    ALERTS {
      int id PK
      int telemetry_id FK
      string severity
      string message
      string status
      datetime created_at
    }
    MAINTENANCE_LOGS {
      int id PK
      int device_id FK
      int user_id FK
      string activity
      text notes
      datetime performed_at
    }
```

Keterangan:
- PK (Primary Key): identitas unik setiap record.
- FK (Foreign Key): menghubungkan record dengan tabel induk.
- UK (Unique Key): mencegah username, device_code, atau sensor_code duplikat.
- Satu device memiliki banyak sensor dan maintenance log.
- Satu sensor menghasilkan banyak telemetry.
- Satu telemetry dapat memicu alert.
- Satu user dapat mencatat banyak maintenance log.

## 3. Atribut dan aturan data
- `users`: id (PK), username (unik), full_name, role (`admin`/`technician`), created_at.
- `devices`: id (PK), device_code (unik), name, location, status (`active`/`inactive`/`maintenance`), created_at.
- `sensors`: id (PK), device_id (FK), sensor_code (unik), sensor_type (`temperature`/`humidity`/`other`), unit, min_threshold, max_threshold.
- `telemetry`: id (PK), sensor_id (FK), value, recorded_at.
- `alerts`: id (PK), telemetry_id (FK), severity (`warning`/`critical`), message, status (`open`/`acknowledged`/`resolved`), created_at.
- `maintenance_logs`: id (PK), device_id (FK), user_id (FK), activity, notes, performed_at.

## 4. Daftar endpoint

Semua endpoint kecuali `GET /api/health` membutuhkan header `X-API-Key: dev-iot-key-change-me`.

| Method | Endpoint | Fungsi | Status utama |
|---|---|---|---|
| GET | /api/health | Cek API | 200 |
| POST | /api/users | Buat pengguna | 201, 400 |
| GET | /api/devices | Daftar + search/filter/sort/page | 200 |
| POST | /api/devices | Tambah perangkat | 201, 400 |
| GET | /api/devices/{id} | Detail perangkat | 200, 404 |
| PUT | /api/devices/{id} | Ubah perangkat | 200, 404 |
| DELETE | /api/devices/{id} | Hapus perangkat | 204, 404 |
| GET/POST | /api/sensors | Daftar/tambah sensor | 200, 201 |
| GET/PUT/DELETE | /api/sensors/{id} | Detail/ubah/hapus sensor | 200, 204, 404 |
| GET/POST | /api/telemetry | Daftar/kirim telemetri | 200, 201 |
| GET/DELETE | /api/telemetry/{id} | Detail/hapus telemetri | 200, 204, 404 |
| GET | /api/alerts | Daftar alert; filter status/severity | 200 |
| PATCH | /api/alerts/{id} | Ubah status alert | 200, 400, 404 |
| GET/POST | /api/maintenance-logs | Daftar/tambah pemeliharaan | 200, 201 |

### Contoh request dan response utama

Tambah perangkat:
```http
POST /api/devices
X-API-Key: dev-iot-key-change-me
Content-Type: application/json

{
  "device_code": "ESP32-001",
  "name": "ESP32 Ruang Server",
  "location": "Ruang Server",
  "status": "active"
}
```
Response `201 Created`:
```json
{
  "success": true,
  "data": {
    "id": 1,
    "device_code": "ESP32-001",
    "name": "ESP32 Ruang Server",
    "location": "Ruang Server",
    "status": "active",
    "created_at": "2026-11-25T..."
  }
}
```

Kirim telemetri:
```http
POST /api/telemetry
X-API-Key: dev-iot-key-change-me
Content-Type: application/json

{"sensor_id": 1, "value": 34.2}
```
Response `201 Created`; jika nilai melebihi `max_threshold`, API otomatis membuat alert berstatus `open` dan severity `critical`.

Pencarian perangkat:
`GET /api/devices?search=ESP32&status=active&sort=name&order=asc&page=1&per_page=10`

Format error konsisten:
```json
{"success": false, "error": {"message": "Field wajib belum diisi: name"}}
```

## 5. Arsitektur MVC
- Model: `models.py` mendefinisikan enam model SQLAlchemy dan relasi database.
- View/representation: response JSON yang dibentuk oleh controller; API tidak memakai template HTML.
- Controller: `controllers/api.py` menangani routing, validasi, logika bisnis, dan response.
- Entry point: `app.py` membuat Flask app, menginisialisasi ORM, mendaftarkan blueprint, dan menjalankan server.

## 6. Alur data IoT
1. Admin membuat device dan sensor beserta batas minimum/maksimum.
2. Perangkat seperti ESP32 + DHT22 membaca suhu/kelembapan.
3. ESP32 mengirim `sensor_id` dan `value` ke `POST /api/telemetry`.
4. API menyimpan data telemetri.
5. Controller membandingkan nilai dengan threshold sensor.
6. Jika di luar batas, API membuat record alert otomatis.
7. Teknisi memeriksa alert dan memperbarui statusnya; aktivitas perbaikan dicatat di maintenance log.

## 7. Validasi dan keamanan dasar
- Field wajib diperiksa sebelum insert.
- Nilai enum status/jenis sensor dibatasi.
- Foreign key dicek sebelum membuat sensor, telemetri, dan maintenance log.
- Unique constraint mencegah kode duplikat.
- API key diwajibkan untuk endpoint selain health check.
- Error database di-rollback dan dikembalikan dalam format JSON.
- Debug mode nonaktif saat server dijalankan.
- Untuk produksi: simpan API key di environment variable, gunakan HTTPS, hashing credential pengguna, rate limiting, audit log, dan otorisasi berbasis role.

## 8. Instalasi dan menjalankan (Windows CMD)

```bat
cd iot_device_monitoring_api
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
py init_db.py
py seed.py
py app.py
```

Server berjalan di `http://127.0.0.1:5000`.
Health check: buka `http://127.0.0.1:5000/api/health`.

Contoh pengujian dengan curl (CMD):
```bat
curl -H "X-API-Key: dev-iot-key-change-me" http://127.0.0.1:5000/api/devices
```

## 9. Automated testing
Jalankan:
```bat
pytest -v
```
Test mencakup health check, pembuatan perangkat berhasil (201), validasi field wajib gagal (400), dan API key tidak valid/tidak ada (401).

## 10. Pengujian manual
Import file `openapi.yaml` ke Postman (Import > File) atau gunakan endpoint dan contoh request pada dokumen ini. Atur header `X-API-Key` untuk semua endpoint selain health.
