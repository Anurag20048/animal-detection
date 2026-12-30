# Model card

- File: yolov8s.pt; supplied by user, unchanged; 22,588,772 bytes.
- SHA-256: 1f47a78bf100391c2a140b7ac73a1caae18c32779be7d310658112f7ac9aa78a
- Provenance: filename suggests Ultralytics YOLOv8s; checkpoint archive integrity verified, model deserialization and class names not verified because the AI dependencies are absent. No claim of training ownership or custom classes.
- Expected COCO animal subset: bird, cat, dog, horse, sheep, cow, elephant, bear, zebra, giraffe. Actual loaded names are exposed by the API. Enhanced monitor intentionally restricts output to this animal allowlist.
- Task: object detection and within-session association with ByteTrack. Confidence is not a calibrated probability. Tracking IDs are not permanent biological identities.
- Intended environment: Windows 11, 16 GB RAM, Ryzen 5 5600H, GTX 1650 4 GB. CPU fallback/selection, adjustable image size, frame skip and FP32. Actual latency, VRAM and accuracy unmeasured.
- Limitations: distant/small animals, poor lighting, unusual camera angles, domain shift, occlusion, rare species. Not reliable for safety-critical surveillance without validation and human oversight.
- License: existing repository MIT covers its source only as applicable. Check the original weights and Ultralytics terms before redistribution, publication or commercial use. A checksum establishes integrity, not safety or license provenance. PyTorch checkpoint serialization may execute code; use only weights you trust.
- Custom model workflow: train/evaluate with trusted local weights. To replace bundled weights, explicitly review provenance and update checksum, expected class list and tests. Do not silently replace the supplied checkpoint. Model accuracy report is blocked by missing independent labeled dataset.
