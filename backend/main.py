from fastapi import HTTPException, FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Request, Response
from secrets import token_urlsafe
from time import monotonic
from collections import Counter
from tempfile import TemporaryDirectory
from pathlib import Path
from threading import Lock

MAX_BYTES = 25 * 1024 * 1024
worker = Lock()


def analyze(path):
    try:
        from utils import process_video
        return process_video(path)
    except (ImportError, OSError) as exc:
        raise HTTPException(503, "Install the local video dependencies and model files.") from exc

from models import Session, Vehicle

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["*"], allow_headers=["*"])

# Keep only the latest result and disclose it only to the uploading browser.
processed = []
report_lock = Lock()
owner = None
expires = 0


def current_report(request, response):
    response.headers["Cache-Control"] = "private, no-store"
    with report_lock:
        if monotonic() >= expires:
            processed.clear()
        if owner and request.cookies.get("report_id") == owner:
            return processed.copy()
        return []


@app.post("/upload-video")
def upload(response: Response, file: UploadFile = File(...)):
    if file.content_type != "video/mp4":
        raise HTTPException(415, "Choose an MP4 video.")
    if not worker.acquire(blocking=False):
        raise HTTPException(409, "Another video is processing. Try again shortly.")
    try:
        global owner, expires
        with report_lock:
            owner = None
            processed.clear()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "input.mp4"
            size = 0
            with path.open("wb") as target:
                while chunk := file.file.read(1024 * 256):
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise HTTPException(413, "Choose a video up to 25 MiB.")
                    target.write(chunk)
            if not size:
                raise HTTPException(400, "The video is empty.")
            try:
                results = analyze(str(path))
            except ValueError as exc:
                raise HTTPException(422, "Use a decodable MP4 up to 3600 frames and 3840 x 2160 pixels per frame.") from exc
            with report_lock:
                processed[:] = results
                owner = token_urlsafe(32)
                expires = monotonic() + 900
                response.set_cookie("report_id", owner, max_age=900, httponly=True, samesite="strict")
                response.headers["Cache-Control"] = "private, no-store"
            return {"results": results}
    finally:
        worker.release()


@app.get("/vehicle/{plate}")
def get_vehicle(plate: str):
    with Session() as session:
        v = session.query(Vehicle).filter_by(plate=plate).first()
    if v:
        return {"plate": v.plate, "violations": v.violations, "category": v.category}
    raise HTTPException(404, "Vehicle not found.")

@app.get("/risk-reports")
def reports(request: Request, response: Response):
    processed = current_report(request, response)
    if not processed:
        return {"total": 0, "violators": 0, "avg_speed": 0, "high_risk": 0}
    total = len(processed)
    violators = sum(1 for x in processed if x["flags"])
    avg = sum(x["speed"] for x in processed) / total
    high = sum(1 for x in processed if x["risk"]["level"] == "High")
    return {"total": total, "violators": violators, "avg_speed": round(avg,1), "high_risk": high}

@app.get("/analytics")
def analytics(request: Request, response: Response):
    processed = current_report(request, response)
    if not processed:
        return {"risk_distribution": {"Low": 0, "Medium": 0, "High": 0}, "top_plates": []}
    risk_count = {"Low":0, "Medium":0, "High":0}
    for x in processed:
        risk_count[x["risk"]["level"]] += 1
    return {
        "risk_distribution": risk_count,
        "top_plates": [plate for plate, _ in Counter(x["plate"] for x in processed if x["plate"] != "UNKNOWN").most_common(3)]
    }

@app.post("/sample")
def sample(response: Response):
    global owner, expires
    if not worker.acquire(blocking=False):
        raise HTTPException(409, "Processing another report.")
    try:
        from utils import calculate_risk_score
        rows = []
        for number, speed in enumerate((24, 75, 105), 1):
            rows.append(dict(plate=f"DEMO-{number:03}", speed=speed, type="car",
                             risk=calculate_risk_score(speed, "car", number, False),
                             flags=["Overspeed"] if speed > 80 else []))
        with report_lock:
            processed[:] = rows
            owner = token_urlsafe(32)
            expires = monotonic() + 900
            response.set_cookie("report_id", owner, max_age=900, httponly=True, samesite="strict")
            response.headers["Cache-Control"] = "private, no-store"
        return {"results": rows}
    finally:
        worker.release()
