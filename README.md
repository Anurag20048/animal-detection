# Animal Detection & Re-Identification System

> A computer-vision system for detecting animals, tracking them across video frames, and assigning persistent visual identities.

## 🚀 Overview
This project combines object detection, multi-object tracking, and visual feature extraction to create an end-to-end animal monitoring workflow. It processes images, video, and camera streams and presents detection, identity, history, analytics, and reporting through a web interface.

## 📸 Demo
![Dashboard interface preview](docs/dashboard-preview.svg)

## ✨ Features
- YOLO-based animal detection
- ByteTrack object tracking
- Persistent animal IDs
- ResNet50 visual embeddings
- Cosine-similarity matching
- Camera registry and detection metadata
- Animal profiles and history
- FastAPI backend with Django models/admin
- Web dashboard
- Image, webcam, and video workflows
- CSV/PDF reporting
- Automated regression tests and CI

## 🛠️ Tech Stack
Python · YOLO/Ultralytics · PyTorch · TorchVision · OpenCV · ByteTrack · FastAPI · Django · SQLite · HTML/CSS/JavaScript · Bootstrap · Chart.js · Pytest · GitHub Actions

## 📦 Installation
```bash
git clone https://github.com/Anurag20048/animal-detection.git
cd animal-detection
python -m venv .venv
```

Windows:
```powershell
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

## ▶️ Usage
```bash
cd backend
uvicorn app:app --reload
```

Serve the dashboard:
```bash
python -m http.server 5500 --directory frontend
```

## 📁 Project Structure
```text
animal-detection/
├── backend/
│   ├── api/
│   ├── models/
│   ├── services/
│   ├── database/
│   ├── animals/
│   └── identification/
├── frontend/
├── tests/
├── scripts/
├── docs/
└── README.md
```

## 🔧 Configuration
Use the environment settings documented in `backend/.env.example`, including model and camera configuration.

## 🧪 Running Tests
```bash
pytest -q
```

## 🗺️ Roadmap
- [ ] Expand animal-specific model training
- [ ] Add benchmark datasets and metrics
- [ ] Add advanced monitoring and alerts
- [ ] Cloud deployment

## 🤝 Contributing
Pull requests are welcome. For major changes, open an issue first.

## 📄 License
See the `LICENSE` file.

## 👤 Author
**Anurag Pareek**
- GitHub: https://github.com/Anurag20048
