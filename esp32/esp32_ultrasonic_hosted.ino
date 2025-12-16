#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>

// ====== UBAH INI ======
const char* WIFI_SSID = "WIFI_SSID";
const char* WIFI_PASS = "WIFI_PASS";

const char* SERVER_BASE = "https://YOUR-RENDER-SERVICE.onrender.com";
const char* API_KEY     = "CHANGE_ME";   // harus sama dengan env API_KEY di backend
const char* DRONE_ID    = "drone1";

// Pin HC-SR04
const int PIN_TRIG = 5;
const int PIN_ECHO = 18;

// Threshold lokal (opsional). Server tetap memutuskan.
// Kalau server down, fallback pakai threshold ini.
const float LOCAL_THRESHOLD_CM = 120.0;

// Interval kirim data (ms)
const unsigned long POST_INTERVAL_MS = 300;      // ~3x/detik
const unsigned long DECISION_INTERVAL_MS = 300;

WiFiClientSecure secureClient;
unsigned long lastPost = 0;
unsigned long lastDecision = 0;

float readUltrasonicCM() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 25000); // timeout 25ms ~ 4m
  if (duration == 0) return -1;

  float cm = duration / 58.2; // approximate
  return cm;
}

bool httpPostUltrasonic(float cm) {
  HTTPClient http;
  String url = String(SERVER_BASE) + "/api/v1/ultrasonic";

  http.begin(secureClient, url);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-API-Key", API_KEY);

  String body = String("{\"drone_id\":\"") + DRONE_ID + "\",\"cm\":" + String(cm, 2) + "}";

  int code = http.POST(body);
  http.end();

  return (code >= 200 && code < 300);
}

bool httpGetDecision(bool &avoidOut, float &speedScaleOut) {
  HTTPClient http;
  String url = String(SERVER_BASE) + "/api/v1/decision/" + DRONE_ID;

  http.begin(secureClient, url);
  int code = http.GET();
  if (code < 200 || code >= 300) {
    http.end();
    return false;
  }

  String payload = http.getString();
  http.end();

  // parsing sederhana (tanpa ArduinoJson)
  int idxAvoid = payload.indexOf("\"avoid\":");
  if (idxAvoid >= 0) {
    int start = idxAvoid + 8;
    int end = payload.indexOf(",", start);
    if (end < 0) end = payload.indexOf("}", start);
    String v = payload.substring(start, end);
    v.trim();
    avoidOut = (v.indexOf("true") >= 0);
  }

  int idxSpeed = payload.indexOf("\"speed_scale\":");
  if (idxSpeed >= 0) {
    int start = idxSpeed + 14;
    int end = payload.indexOf(",", start);
    if (end < 0) end = payload.indexOf("}", start);
    String v = payload.substring(start, end);
    v.trim();
    speedScaleOut = v.toFloat();
  }

  return true;
}

void setup() {
  Serial.begin(115200);

  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);

  Serial.print("Connecting WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(300);
    Serial.print(".");
  }
  Serial.println("\nWiFi connected. IP: " + WiFi.localIP().toString());

  // Prototype: skip verifikasi TLS (tidak disarankan untuk produksi)
  secureClient.setInsecure();
}

void loop() {
  unsigned long now = millis();

  float cm = readUltrasonicCM();

  // POST ultrasonic
  if (now - lastPost >= POST_INTERVAL_MS) {
    lastPost = now;
    if (cm > 0) {
      bool ok = httpPostUltrasonic(cm);
      Serial.printf("POST ultrasonic cm=%.2f => %s\n", cm, ok ? "OK" : "FAIL");
    } else {
      Serial.println("Ultrasonic read invalid");
    }
  }

  // GET decision dari server
  if (now - lastDecision >= DECISION_INTERVAL_MS) {
    lastDecision = now;
    bool avoid = false;
    float speedScale = 1.0;
    bool ok = httpGetDecision(avoid, speedScale);

    if (ok) {
      Serial.printf("DECISION server => avoid=%s speed_scale=%.2f\n", avoid ? "true" : "false", speedScale);
    } else {
      // fallback lokal kalau server gagal
      if (cm > 0 && cm <= LOCAL_THRESHOLD_CM) {
        avoid = true;
        speedScale = 0.3;
      } else {
        avoid = false;
        speedScale = 1.0;
      }
      Serial.println("DECISION server FAIL => fallback local");
    }

    // TODO: di sini kamu bisa trigger output ke flight controller/servo/buzzer
    // if (avoid) { ... }
  }
}
