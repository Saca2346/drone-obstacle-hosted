# Drone Obstacle Hosted (ESP32 Ultrasonic + Webcam Python + Hosting)

Proyek ini membuat sistem deteksi halangan **berbasis server/hosting**:
- ESP32 + sensor ultrasonik kirim jarak ke server (HTTPS POST)
- Python (OpenCV) kirim status obstacle dari webcam ke server (HTTPS POST)
- Server (FastAPI) menggabungkan kedua sumber data → keputusan `avoid` & `speed_scale`
- Dashboard web menampilkan status realtime (polling tiap 1 detik)

> Catatan: untuk drone sungguhan, keputusan hindar-rintangan idealnya dilakukan lokal (latensi internet). Tapi sesuai permintaan, sistem ini memang memutuskan di server.

---

## 1) Kebutuhan

### Hardware
- ESP32 DevKit (atau setara)
- Sensor ultrasonik HC-SR04 (atau sejenis)
- **Pembagi tegangan untuk pin ECHO** (karena echo HC-SR04 = 5V sedangkan ESP32 = 3.3V)
  - contoh: R1=1k (dari echo ke GPIO), R2=2k (dari GPIO ke GND) → kira-kira 3.3V
- Kabel jumper
- (Opsional) Laptop/Raspberry Pi + webcam untuk menjalankan `edge_cam/webcam_sender.py`

### Software
- Arduino IDE + board ESP32
- Python 3.10+ untuk edge_cam (di laptop/RPi)
- Akun GitHub
- Hosting backend: Render (gratis)
- Hosting frontend: Cloudflare Pages (gratis) atau AeonFree (statis)

---

## 2) Wiring HC-SR04 ke ESP32 (default pin di sketch)
- VCC → 5V
- GND → GND
- TRIG → GPIO5
- ECHO → GPIO18 **via pembagi tegangan** (jangan langsung)

---

## 3) Deploy BACKEND (FastAPI) ke Render (gratis)

Render punya panduan deploy FastAPI. Jalur umum: buat Web Service, set build & start command. (Lihat dok: https://render.com/docs/deploy-fastapi)

### Langkah
1. Buat repository GitHub, upload folder ini.
2. Masuk Render → **New → Web Service** → connect ke repo GitHub.
3. Pengaturan service:
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. Environment variables:
   - `API_KEY` = misalnya `S3CRET123`
   - `THRESHOLD_CM` = `120` (ambang cm)
   - `STALE_SECONDS` = `5`
5. Deploy → dapat URL semacam: `https://xxxx.onrender.com`

### Test
Buka:
- `https://xxxx.onrender.com/api/health` → harus muncul `{"ok": true, ...}`

> Catatan Render Free: service akan spin down setelah 15 menit tanpa trafik, lalu “bangun” saat ada request; ada batas 750 free instance hours per bulan. (lihat dok Render Free: https://render.com/docs/free)

---

## 4) Deploy FRONTEND Dashboard

### Opsi A (disarankan): Cloudflare Pages
Cloudflare Pages mendukung deploy statis dari repo Git (lihat docs: https://developers.cloudflare.com/pages/get-started/git-integration/).

1. Cloudflare → Workers & Pages → Create application → Pages → Import Git repo (lihat: https://developers.cloudflare.com/pages/framework-guides/deploy-anything/)
2. Saat setup build:
   - Framework preset: None / Static
   - Build command: kosong (atau `echo "no build"`)
   - Build output directory: `frontend`
3. Setelah deploy, edit file `frontend/index.html`:
   - ganti `BACKEND_BASE` ke URL Render kamu.

### Opsi B: AeonFree (statis)
Upload `frontend/index.html` ke public_html, lalu edit `BACKEND_BASE` juga.

---

## 5) Jalankan WEBCAM sender (Python)

Di laptop/RPi:

```bash
cd edge_cam
pip install -r requirements.txt
python webcam_sender.py --server https://xxxx.onrender.com --api-key S3CRET123 --drone-id drone1
```

Jika webcam bukan index 0:
```bash
python webcam_sender.py --server https://xxxx.onrender.com --api-key S3CRET123 --camera 1
```

---

## 6) Upload kode ke ESP32 (Arduino)

Buka `esp32/esp32_ultrasonic_hosted.ino` di Arduino IDE.

Ubah bagian ini:
- `WIFI_SSID`, `WIFI_PASS`
- `SERVER_BASE` = URL Render kamu
- `API_KEY` = sama seperti env backend
- (Opsional) pin TRIG/ECHO sesuai wiring

Upload ke ESP32, buka Serial Monitor.

> Di sketch, `secureClient.setInsecure()` dipakai supaya HTTPS mudah jalan tanpa sertifikat root. Ini **tidak disarankan** untuk produksi.

---

## 7) Cara memastikan semua sudah jalan

1. ESP32 Serial Monitor harus menampilkan `POST ultrasonic ... OK`
2. Laptop/RPi harus menampilkan log `[CV] obstacle=...`
3. Buka dashboard:
   - terlihat cm ultrasonic
   - terlihat status CV
   - terlihat decision `AVOID` atau `CLEAR`

---

## 8) Troubleshooting cepat

- **ESP32 gagal HTTPS**:
  - pastikan URL memakai `https://...`
  - coba jaringan WiFi stabil
  - sementara gunakan `setInsecure()` (sudah aktif di sketch)
- **HC-SR04 hasil random / 0**:
  - cek kabel
  - echo harus via pembagi tegangan
  - pastikan GND common
- **Render tidur**:
  - kalau ESP32 berhenti mengirim, Render bisa spin down setelah idle.

---

## File penting
- `backend/main.py` : API server
- `frontend/index.html` : dashboard
- `esp32/esp32_ultrasonic_hosted.ino` : firmware ESP32
- `edge_cam/webcam_sender.py` : pengirim data webcam

# drone-obstacle-hosted
