## Camera repair edition

Extract in a fresh directory. Run setup_windows.bat and run_app.bat. Open http://127.0.0.1:8000 and choose Live monitoring → Open camera. Allow permission. The browser sends sampled images to the local detector at /detect/frame. These frames are not saved in history. Stop the browser preview before using server camera tracking. Close any older server on the same port first.

For a CPU model check run diagnose.bat, or drag a local cat or dog photo onto it. Review diagnosis.txt for errors. A blank-frame check only verifies execution. If no animals are found, choose cpu, clear the class filter and try confidence 0.20. The original reports below describe the previous build. See reports/camera-tests.txt for this revision. Browser hardware and real YOLO inference still require local verification.

# Wildlife Monitor — Animal Detection System

**Author:** [Anurag Pareek](https://github.com/Anurag20048)

A local computer-vision application for wildlife and livestock monitoring. The enhanced monitor uses the supplied YOLO checkpoint, Ultralytics ByteTrack, OpenCV, PyTorch, FastAPI, SQLite and a responsive, dependency-free HTML/CSS/JavaScript dashboard. The original FastAPI/Django re-identification backend and frontend remain in the repository as a separate legacy workflow.

## Features

- Single and batch image detection; original/annotated previews, class names, confidence, bounding boxes and image download.
- Background video and live camera jobs; ByteTrack IDs, current counts, unique track counts, trajectories, line crossings, ROI entries/exits, progress, cancellation, FPS and MP4 export when the encoder is available.
- Configurable class, confidence and IoU thresholds; 320–960 image size; frame skipping; CPU/automatic CUDA device selection.
- Alert rules for selected species, current count, confidence and ROI intrusion, with per-session cooldown; snapshots and timestamps.
- Persistent SQLite detection history, settings, alerts, session status, source names, checkpoint hash, search, pagination, charts, retention and CSV export.
- Real model evaluation and dataset validation scripts; no invented scores.

## Installation (Windows 11)

1. Extract this ZIP into a normal folder. Open the extracted project folder containing **setup_windows.bat**.
2. Install an official Python 3.10, 3.11 or 3.12 interpreter with the Windows launcher. The script checks available versions (prefers 3.11).
3. Double-click **setup_windows.bat** or run it from Command Prompt. It creates .venv, installs the candidate pinned requirements, checks the supplied weight checksum, reports CUDA availability and creates the local database.
4. Run **run_app.bat** and open [http://127.0.0.1:8000](http://127.0.0.1:8000). The API reference is at [/docs](http://127.0.0.1:8000/docs).

The first full dependency installation needs internet and several GB of disk space. It has not been verified on the target laptop in this build environment. If using the GTX 1650, install a matching CUDA-enabled **torch 2.6.0 / torchvision 0.21.0** build (e.g. compatible CUDA 11.8 wheels) according to the official PyTorch installation selector and your NVIDIA driver. Check with `python -c "import torch; print(torch.cuda.is_available())"`. Start with automatic device, image size 640 or 416, frame skip 2 and batch 4 for training; decrease image size/batch for memory errors. The defaults intentionally use FP32 inference for compatibility. Explicit CUDA mode reports unavailable CUDA; auto image inference can fall back to CPU on GPU OOM.

Manual installation (PowerShell):

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scripts.check_setup
.\.venv\Scripts\python.exe -m uvicorn wildlife.api:app --host 127.0.0.1 --port 8000
```

For dashboard-only checks, install `requirements-dashboard.txt` instead (inference will be unavailable). Linux: use `python3 -m venv .venv`, `source .venv/bin/activate` and equivalent commands. Always use one server worker and bind to loopback. Do not expose this unauthenticated local monitor publicly.

## Architecture

```mermaid
flowchart LR
    Browser[Local browser dashboard] --> API[FastAPI]
    API --> Validate[Validated uploads / settings]
    Validate --> Engine[Serialized YOLO inference]
    Engine --> Tracker[ByteTrack for video/live]
    Tracker --> Counter[Current and unique tracks / ROI / line]
    Engine --> Alerts[Alert rules]
    Counter --> Alerts
    Engine --> SQLite[(SQLite)]
    Counter --> SQLite
    Alerts --> SQLite
    SQLite --> API
    Engine --> Assets[Local annotated assets]
    Assets --> API
```

## Data and model

Only one supplied checkpoint, `yolov8s.pt` (22,588,772 bytes), was present. SHA-256: `1f47a78bf100391c2a140b7ac73a1caae18c32779be7d310658112f7ac9aa78a`. The archive container passed integrity checks. This appears to be the standard YOLOv8s checkpoint by filename, **not independently verified by Python model loading**. Expected COCO animal classes: bird, cat, dog, horse, sheep, cow, elephant, bear, zebra, giraffe. Actual supported labels appear after loading. Buffalo was supported by the original mapping but is not a standard COCO animal class; no custom buffalo checkpoint/dataset was supplied. Do not claim additional species support.

No training images, annotations, data.yaml, split manifest, training results, or independent test set were supplied. Actual class distributions, precision, recall, mAP, FPS and confusion matrices are **not available**.

```bash
python -m training.dataset_audit path/to/data.yaml
python -m training.train --data path/to/data.yaml --weights yolov8s.pt --device cpu --batch 4
python -m training.evaluate --data path/to/data.yaml --weights yolov8s.pt --device cpu
python -m training.benchmark path/to/licensed-image.jpg --device cpu
```

Evaluation writes measured metrics to reports/metrics.json and plots to the Ultralytics run directory. A custom trained checkpoint is not automatically installed into the monitor; the default bundled checkpoint remains hash-locked. See [model card](docs/model_card.md).

## Project layout

| Path | Purpose |
|---|---|
| wildlife/ | New local API, SQLite, model loading, tracking/counting and alert rules |
| web/ | New responsive wildlife dashboard |
| backend/, frontend/ | Preserved legacy livestock identity workflow |
| training/ | Dataset audit, training, evaluation and benchmark |
| scripts/ | Setup verification, runtime check, screenshot capture |
| tests/ | New and legacy regression checks |
| docs/, reports/ | Guides and factual verification evidence |
| screenshots/ | Instructions for capturing actual app screenshots |
| yolov8s.pt | Supplied checkpoint, unchanged |

## API and verification

See [API documentation](docs/api_documentation.md). Run `run_tests.bat` (or `python -m unittest discover -s tests -p test_monitor.py -v`). In the build environment, **14 new deterministic tests and 15 existing pure-function checks passed**. AI inference, GPU, webcam, full legacy suite, clean Windows installation, Docker, and browser UI interaction are unverified. See [testing report](reports/testing_report.md) and [final status](reports/final_project_status.md). No real screenshots were captured because the Chromium binary was absent; [capture instructions](screenshots/README.md).

## Legacy identity workflow

The original backend/frontend remain available separately: install `backend/requirements.txt` in a separate environment, set SECRET_KEY and ADMIN_PASSWORD before first launch, then run `cd backend` and `python -m uvicorn app:app --host 127.0.0.1 --port 8000`. Serve frontend/ on 5500 from a separate terminal. The new monitor and legacy app must not use the same port or camera simultaneously. Legacy storage is separate. Biometrics are appearance estimates, not verified identity or veterinary health assessments. See backend/README.md (historical instructions may reference old model defaults). Legacy deployment is not production-ready.

## Licensing and publication

The original repository contains an MIT LICENSE for the source. It has been preserved, not replaced. Ultralytics software/checkpoint licensing is separate; review the applicable AGPL-3.0 or commercial licensing terms and verify the supplied checkpoint provenance and redistribution permission before uploading any weights or derived model. No dataset was supplied. Confirm licensing for all images, videos, and new training data. The privately delivered archive retains the original checkpoint; no Git remote was configured or modified and nothing was published.

Suggested repository: Animal-Detection-System. Description: AI-powered animal detection, tracking, counting and wildlife monitoring using YOLO, PyTorch, OpenCV and interactive analytics. Topics: computer-vision, yolo, pytorch, opencv, animal-detection, object-tracking, wildlife-monitoring, python. See [deployment guide](docs/deployment_guide.md) before pushing.
