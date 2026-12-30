# Animal Detection & Re-Identification

A computer vision application that detects animals in video, follows them across frames and compares sightings using visual features.

**Tech stack**  Ultralytics YOLO · ByteTrack · PyTorch · OpenCV · FastAPI · Django

## What to try

Load a video or camera stream and inspect the animal IDs across consecutive frames. Use the dashboard to review detection history, animal profiles and reports.

![Dashboard preview](docs/dashboard-preview.svg)

## How it works

The [detection service](backend/services/detection_service.py) calls the [YOLO detector](backend/models/detector.py) with persistent tracking enabled. ByteTrack associates detections between frames. The [animal service](backend/services/animal_service.py) manages sighting records and identity matching.

A tracking ID links observations within a sequence. Visual similarity helps compare separate sightings, where identity remains an estimate.

## Run locally

Use Python 3.11 with the Windows launcher. Start the API in the first terminal. Use Git and Windows Command Prompt.

```cmd
git clone https://github.com/Anurag20048/animal-detection.git
cd animal-detection
py -3.11 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r backend\requirements.txt
cd backend
python -m uvicorn app:app --reload
```

Start the dashboard in a **second terminal at the repository root**.

```cmd
.venv\Scripts\python.exe -m http.server 5500 --bind 127.0.0.1 --directory frontend
```

Open [the dashboard](http://127.0.0.1:5500/). It expects the API at `http://127.0.0.1:8000`. Check [the environment example](backend/.env.example) for the weights path, tracker and camera settings.

## Verification

Run the [regression suite](.github/workflows/ci.yml) from the repository root.

```cmd
.venv\Scripts\python.exe -m pip install pytest
.venv\Scripts\python.exe -m pytest -q
```

## Scope and limitations

Occlusion, similar-looking animals and camera changes can cause identity switches. Regression tests alone cannot establish detection accuracy or tracking speed. See the [license](LICENSE) for repository terms.

## Author

[Anurag Pareek](https://github.com/Anurag20048)
