# Enhanced API

Run `python -m uvicorn wildlife.api:app --host 127.0.0.1 --port 8000`. Open /docs and /openapi.json. Intended for a trusted local user only; no authentication or public CORS. Host and cross-site/origin controls restrict browser access. Do not change host binding or publish without an authenticated gateway and security review.

| Method | Route | Description |
|---|---|---|
| GET | /health | Model available/loaded, busy job, active session |
| GET | /models | Bundled model metadata |
| GET | /classes | Expected and verified labels |
| GET | /model/metrics | Actual evaluation report, or not_evaluated |
| GET / PUT | /settings | Read/replace validated inference settings |
| POST | /detect/image | Multipart file, annotated snapshot, boxes, class, confidence, latency |
| POST | /detect/video | Multipart file, accepted background job ID |
| POST | /detect/live | JSON index and optional configured_rtsp boolean |
| GET | /sessions | Recent sessions |
| GET | /sessions/{sid} | Job progress, status, FPS, counts, preview and export |
| POST | /sessions/{sid}/cancel | Request cooperative cancellation |
| GET | /detections | species, source, min_confidence, limit, offset |
| GET | /analytics | Actual recorded events, by class/day/confidence |
| GET | /alerts | limit and offset |
| GET | /asset/{filename} | Managed JPEG or finalized MP4 |
| GET | /export.csv | All detection events |
| DELETE | /retention?days=30 | Remove expired completed sessions |

Image upload 15 MiB and 20 MP, accepted JPEG/PNG/BMP/WebP by decoded content. Video upload 256 MiB; extension allowlisted, content decoded in background. Input files use generated names and are removed after job; previews and exports are local. HTTP 400 invalid data, 403 blocked origin, 404 absent record, 409 busy/not active, 413 too large, 415 unsupported video extension, 422 schema error, 503 model unavailable. Video decoding or camera errors appear in job status.

```bash
curl http://127.0.0.1:8000/health
curl -F "file=@animal.jpg" http://127.0.0.1:8000/detect/image
curl -F "file=@animals.mp4" http://127.0.0.1:8000/detect/video
```
