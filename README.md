# Road Sentinel preview

A local traffic dashboard for synthetic data. Explore the report with the sample button without downloading weights. The chart uses illustrative risk scores. No real records, footage or checkpoints are included.

## Start

From backend with Python 3.11+ run

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

From frontend with Node 22 run `npm ci`, `npm test -- --watchAll=false --runInBand`, then `npm start`. Use localhost:3000 and its API proxy. Use `npm run build` for a production bundle.

## Optional video pipeline

Install ultralytics and easyocr separately and supply your own trusted, compatible vehicle checkpoint via ROAD_MODEL_PATH and locally installed English EasyOCR weights. Review terms before using models. Use only synthetic MP4s under 25 MiB and 3600 frames. Sampling and centroid estimates are uncalibrated. Never use for enforcement. Tests decode generated video with simulated inference.

A single in-memory report is shared across tabs in the same browser session for up to 15 minutes. A new upload replaces it. Run one server worker locally.
