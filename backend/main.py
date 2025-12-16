import os
import time
from typing import Dict, Any, Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

API_KEY = os.getenv("API_KEY", "CHANGE_ME")
THRESHOLD_CM = float(os.getenv("THRESHOLD_CM", "120"))  # default: 120cm
STALE_SECONDS = int(os.getenv("STALE_SECONDS", "5"))    # data dianggap basi setelah 5 detik

app = FastAPI(title="Drone Obstacle Hosted API", version="1.0.0")

# CORS supaya dashboard statis bisa akses API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # untuk demo; production: batasi domain kamu
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory state (non-persistent)
STATE: Dict[str, Dict[str, Any]] = {}

def _auth(x_api_key: Optional[str]):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")

def _now() -> float:
    return time.time()

def _get_state(drone_id: str) -> Dict[str, Any]:
    if drone_id not in STATE:
        STATE[drone_id] = {
            "drone_id": drone_id,
            "ultrasonic": {"cm": None, "ts": None},
            "cv": {"obstacle": None, "confidence": None, "ts": None},
            "decision": {"avoid": None, "speed_scale": None, "reason": None, "ts": None},
        }
    return STATE[drone_id]

def _compute_decision(s: Dict[str, Any]) -> Dict[str, Any]:
    now = _now()
    u = s["ultrasonic"]
    c = s["cv"]

    u_ok = u["ts"] is not None and (now - u["ts"]) <= STALE_SECONDS and u["cm"] is not None
    c_ok = c["ts"] is not None and (now - c["ts"]) <= STALE_SECONDS and c["obstacle"] is not None

    avoid = False
    reasons = []

    # 1) dari ultrasonic
    if u_ok:
        if float(u["cm"]) <= THRESHOLD_CM:
            avoid = True
            reasons.append(f"ultrasonic<=threshold ({u['cm']}cm<= {THRESHOLD_CM}cm)")
    else:
        reasons.append("ultrasonic_stale_or_missing")

    # 2) dari webcam
    if c_ok:
        if bool(c["obstacle"]) is True:
            avoid = True
            conf = c.get("confidence")
            reasons.append(f"cv_obstacle_true(conf={conf})")
    else:
        reasons.append("cv_stale_or_missing")

    # Speed scale sederhana (0.2..1.0) berdasarkan jarak ultrasonic kalau tersedia
    speed_scale = 1.0
    if u_ok:
        cm = float(u["cm"])
        if cm <= THRESHOLD_CM:
            speed_scale = max(0.2, min(1.0, cm / THRESHOLD_CM))
    else:
        speed_scale = 0.5

    return {
        "avoid": bool(avoid),
        "speed_scale": float(speed_scale),
        "reason": "; ".join(reasons),
        "ts": now,
    }

class UltrasonicIn(BaseModel):
    drone_id: str = Field(..., examples=["drone1"])
    cm: float = Field(..., ge=0, examples=[87.3])

class CVIn(BaseModel):
    drone_id: str = Field(..., examples=["drone1"])
    obstacle: bool = Field(..., examples=[True])
    confidence: float = Field(0.0, ge=0.0, le=1.0, examples=[0.72])

@app.get("/api/health")
def health():
    return {"ok": True, "ts": _now()}

@app.get("/api/v1/drones")
def list_drones():
    return {"drones": sorted(list(STATE.keys())), "ts": _now()}

@app.post("/api/v1/ultrasonic")
def post_ultrasonic(payload: UltrasonicIn, x_api_key: Optional[str] = Header(default=None)):
    _auth(x_api_key)
    s = _get_state(payload.drone_id)
    s["ultrasonic"] = {"cm": float(payload.cm), "ts": _now()}
    s["decision"] = _compute_decision(s)
    return {"ok": True, "state": s}

@app.post("/api/v1/cv")
def post_cv(payload: CVIn, x_api_key: Optional[str] = Header(default=None)):
    _auth(x_api_key)
    s = _get_state(payload.drone_id)
    s["cv"] = {"obstacle": bool(payload.obstacle), "confidence": float(payload.confidence), "ts": _now()}
    s["decision"] = _compute_decision(s)
    return {"ok": True, "state": s}

@app.get("/api/v1/state/{drone_id}")
def get_state(drone_id: str):
    s = _get_state(drone_id)
    s["decision"] = _compute_decision(s)
    return s

@app.get("/api/v1/decision/{drone_id}")
def get_decision(drone_id: str):
    s = _get_state(drone_id)
    s["decision"] = _compute_decision(s)
    return s["decision"]
