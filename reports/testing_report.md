# Testing report — December 30, 2026

## Actual verification
- Environment: Python 3.12.16, Linux, FastAPI, Pydantic, Pillow, httpx, NumPy preinstalled. Target Windows hardware unavailable.
- 14 new deterministic unittest checks passed: parsing, bounds, ROI/line counts, no-ID counts, cooldown, dedup, persistence, API routes, test-double image result, invalid upload, validation, origins, missing records, retention and busy lock.
- 15 existing pure Python regression checks passed when invoked directly (detector mapping/result parser, camera registry, identity-event metadata, recognition similarity and frontend static route contract).
- Python compileall and Node syntax checks passed.
- Checkpoint internal ZIP CRC check and SHA-256 verified.
- Standalone API TestClient requests returned 200 for root, health, analytics, settings, classes, metrics and OpenAPI docs.
- New inference test uses a deliberately fake test engine and synthetic image fixture, not a model prediction. No mock data were saved in the project.
- Test output: monitor_test_output.txt and legacy_partial_tests.txt.

## Blocked / not tested
- Dependency installation: package index could not resolve pytest/OpenCV. Missing actual cv2, torch, torchvision, ultralytics, SQLAlchemy, Django and other legacy requirements.
- Full pytest legacy suite, actual model loading, image/video inference, ByteTrack, camera/RTSP, GPU/CPU benchmarking, video writer/export and Windows installation blocked by missing dependencies/hardware; not asserted as working at runtime.
- Playwright available but Chromium executable missing. Real screenshots and manual UI interaction blocked. Static frontend syntax and API integration were tested, not visual rendering.
- Independent evaluation blocked by missing dataset. Docker build, GitHub Actions remote run, security dependency audit and clean clone install not performed.
- No deployment or publishing performed.

## Next verification
Run setup_windows.bat, run_tests.bat, actual local image/video/camera checks, evaluate with a licensed independent dataset, then capture actual screenshots. Report exact failures and performance. Review the retained legacy identity workflow separately.

Additional dataset-audit fixture checks passed (valid labels/class counts, cross-split exact duplicate, invalid class/box). See dataset_audit_test.txt. Synthetic fixtures were temporary, not actual dataset evidence.
