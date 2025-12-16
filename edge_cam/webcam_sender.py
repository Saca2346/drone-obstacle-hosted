import argparse
import time
import requests
import cv2
import numpy as np

def post_cv(server_base: str, api_key: str, drone_id: str, obstacle: bool, confidence: float, timeout=5):
    url = f"{server_base.rstrip('/')}/api/v1/cv"
    headers = {"X-API-Key": api_key, "Content-Type": "application/json"}
    payload = {"drone_id": drone_id, "obstacle": bool(obstacle), "confidence": float(confidence)}
    r = requests.post(url, json=payload, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r.json()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", required=True, help="Contoh: https://YOUR-RENDER-SERVICE.onrender.com")
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--drone-id", default="drone1")
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--send-every", type=float, default=0.3)   # detik
    ap.add_argument("--fg-ratio-th", type=float, default=0.12)  # ambang rasio foreground (0..1)
    args = ap.parse_args()

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError("Webcam tidak bisa dibuka. Coba --camera 1 / cek permission.")

    backsub = cv2.createBackgroundSubtractorMOG2(history=200, varThreshold=25, detectShadows=True)

    last_send = 0.0
    fail_count = 0

    print("Running webcam obstacle sender. Press Ctrl+C to stop.")
    while True:
        ok, frame = cap.read()
        if not ok:
            time.sleep(0.1)
            continue

        frame_small = cv2.resize(frame, (320, 240), interpolation=cv2.INTER_AREA)
        fgmask = backsub.apply(frame_small)

        fgmask = cv2.medianBlur(fgmask, 5)
        _, fgmask = cv2.threshold(fgmask, 200, 255, cv2.THRESH_BINARY)

        fg_ratio = float(np.count_nonzero(fgmask)) / float(fgmask.size)
        obstacle = fg_ratio >= args.fg_ratio_th

        confidence = max(0.0, min(1.0, fg_ratio / 0.4))

        now = time.time()
        if now - last_send >= args.send_every:
            last_send = now
            try:
                post_cv(args.server, args.api_key, args.drone_id, obstacle, confidence)
                fail_count = 0
                print(f"[CV] obstacle={obstacle} conf={confidence:.2f} fg_ratio={fg_ratio:.3f}")
            except Exception as e:
                fail_count += 1
                print(f"[CV] POST FAIL ({fail_count}): {e}")

if __name__ == "__main__":
    main()
