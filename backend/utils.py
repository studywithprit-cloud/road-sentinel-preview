import cv2
from functools import lru_cache
import numpy as np
from models import Session, Vehicle

from pathlib import Path
import os
@lru_cache(maxsize=1)
def load_models():
    weights = Path(os.getenv("ROAD_MODEL_PATH", str(Path(__file__).with_name("yolov8n.pt"))))
    if not weights.is_file():
        raise FileNotFoundError("Set ROAD_MODEL_PATH to a trusted local checkpoint.")
    from ultralytics import YOLO
    import easyocr
    return YOLO(str(weights)), easyocr.Reader(["en"], gpu=False, download_enabled=False)


def calculate_risk_score(speed, vtype, violations, is_night):
    speed_factor = max(0, min((speed - 60) / 40, 1))
    type_risk = {'truck': 0.8, 'bike': 0.6, 'car': 0.4}.get(vtype, 0.5)
    violation_factor = min(violations / 5, 1)
    time_factor = 0.7 if is_night else 0.3

    score = (0.4 * speed_factor) + (0.2 * type_risk) + (0.2 * violation_factor) + (0.2 * time_factor)
    score = int(score * 100)
    level = "Low" if score <= 30 else "Medium" if score <= 70 else "High"
    return {"score": score, "level": level}

def process_video(video_path):
    cap = cv2.VideoCapture(video_path)
    try:
        with Session() as session:
            return scan(cap, session)
    finally:
        cap.release()


def scan(cap, session):
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    results = []
    prev_centroids = {}
    frame_idx = 0

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        frame_idx += 1
        if frame_idx > 3600 or frame.shape[0] * frame.shape[1] > 3840 * 2160:
            raise ValueError("Video exceeds processing limits")
        if (frame_idx - 1) % 5 != 0:
            continue

        # simple night detection
        brightness = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).mean()
        is_night = brightness < 90

        model, reader = load_models()
        detections = model(frame, verbose=False)[0]

        for box in detections.boxes:
            if int(box.cls) not in [2,3,5,7]:  # car,moto,bus,truck
                continue

            x1,y1,x2,y2 = map(int, box.xyxy[0])
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(frame.shape[1], x2), min(frame.shape[0], y2)
            if x2 <= x1 or y2 <= y1:
                continue
            plate_crop = frame[y1:y2, x1:x2]

            ocr_result = reader.readtext(plate_crop, detail=0, paragraph=False)
            plate = ocr_result[0] if ocr_result else "UNKNOWN"

            cx = (x1 + x2) // 2
            cy = (y1 + y2) // 2
            track_id = (cx // 10 * 10000) + (cy // 10)   # very simple fake id

            speed = 0
            if track_id in prev_centroids and frame_idx > prev_centroids[track_id][2]:
                dx = cx - prev_centroids[track_id][0]
                dy = cy - prev_centroids[track_id][1]
                dist = (dx**2 + dy**2)**0.5
                speed = dist * fps * 0.06 * 3.6 / (frame_idx - prev_centroids[track_id][2])   # rough pixels to km/h

            prev_centroids[track_id] = (cx, cy, frame_idx)

            veh = session.query(Vehicle).filter_by(plate=plate).first()
            violations = veh.violations if veh else 0
            vtype = veh.category if veh else "car"

            risk = calculate_risk_score(speed, vtype, violations, is_night)

            flags = []
            if speed > 80: flags.append("Overspeed")
            if violations >= 3: flags.append("Repeat")

            results.append({
                "plate": plate,
                "speed": round(speed, 1),
                "risk": risk,
                "flags": flags,
                "type": vtype
            })

    if not frame_idx:
        raise ValueError("No frames")
    return results