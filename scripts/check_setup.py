import hashlib
from wildlife.core import DATA, WEIGHTS, EXPECTED_SHA256, Store
import torch
if not WEIGHTS.is_file() or hashlib.sha256(WEIGHTS.read_bytes()).hexdigest()!=EXPECTED_SHA256:
    raise SystemExit("Missing or modified checkpoint.")
print("Checkpoint checksum verified.")
print("CUDA available:",torch.cuda.is_available())
if torch.cuda.is_available(): print("GPU:",torch.cuda.get_device_name(0))
Store(DATA)
print("Local SQLite storage initialized.")
