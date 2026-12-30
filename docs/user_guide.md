# User guide

Start setup_windows.bat once, then run_app.bat. Navigate to http://127.0.0.1:8000.

- **Overview:** actual saved event totals and recent alerts. A fresh database is empty.
- **Image detection:** select one or more image files; Run detection; inspect class, confidence, boxes and download the annotated image. This uses the saved Settings.
- **Video detection:** select a local video and Process video. Poll progress and per-frame results; cancel when needed and download the completed annotated MP4 when compatible encoder is available. Frame skipping changes output frame rate; no audio is copied.
- **Live monitoring:** choose camera index 0–15, or configure WILDLIFE_RTSP_URL in your local shell before launch and select RTSP. Never expose camera credentials. Start then Stop. A failed camera shows an error; release or unplug competing applications before retrying.
- **Analytics and history:** inspect saved event totals, types, confidence bands, daily trends, filter by species/source/confidence, paginate and export CSV. Snapshots open locally.
- **Alerts:** configure a selected-species list, threshold, confidence or ROI rule in Settings, adjust cooldown; view snapshots and alerts. No email sending is implemented.
- **Model performance:** checkpoint state and independently measured evaluation results only. No test data means no scores.
- **Settings:** confidence/IoU (0–1), image size multiple of 32, CPU/auto/CUDA, frame skip, classes and normalized line/ROI. Saved settings apply to the next session. Retention deletes old completed sessions permanently and removes unused files.

Unique tracker IDs are session-local estimates, not verified unique animals. Monitor data lives under monitor_data by default; back it up while the server is stopped.
