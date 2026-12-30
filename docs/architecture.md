# Architecture and counting semantics

The enhanced monitor is independent of the retained legacy identity API. One single Uvicorn worker serializes the model with a lock, so concurrent image/video/live requests receive HTTP 409 rather than consuming GPU memory or overwriting the tracker. Model initialization is lazy and validates the exact supplied checkpoint SHA-256 first. Do not use arbitrary external checkpoint files. Model parsing uses the Ultralytics results rather than inferred species names.

```mermaid
flowchart TD
    A[Uploaded image] --> B[Size limit and Pillow decoding]
    B --> C[YOLO with validated options]
    C --> D[Filter actual animal class labels]
    D --> E[Annotate and persist sightings]
    E --> F[Show/download result]
```

```mermaid
flowchart TD
    A[Local video or webcam] --> B[OpenCV capture]
    B --> C[Frame skip]
    C --> D[YOLO track persist / ByteTrack]
    D --> E[Current class counts]
    D --> F[First-seen track IDs]
    D --> G[Center trajectories]
    G --> H[ROI and virtual line transitions]
    F --> I[(SQLite events)]
    E --> J[Alert rules and thresholds]
    H --> J
    J --> K[(Alerts and snapshots)]
    D --> L[Preview / video writer]
    L --> M[Polling UI]
```

## Storage

Session rows carry the source label, model checksum, status, UTC creation time and validated configuration snapshot. Events carry confidence, class, bounding box, track ID and snapshot. A partial unique index on session/track prevents repeated video records; images have null track IDs and one event per detection. Current count is frame-local. Frame observations count every processed detection (including unassigned tracker IDs) and are not unique animals. Line crossing counts changes of side of a vertical normalized line; entry includes tracks first seen within the normalized ROI; exits count observed inside-to-outside transitions. Disappearance does not count as exit. Occlusion, identity switches, video skipping and tracker reinitialization can alter counts.

SQLite WAL and foreign keys are enabled. Schema v1 is initialized on first start. The app marks incomplete sessions interrupted on restart and cleans orphaned input uploads. It assumes one process with one data directory. Legacy storage and identity profiles are not migrated.
