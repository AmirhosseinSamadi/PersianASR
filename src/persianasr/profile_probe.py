"""Short-lived CUDA capability check for CPU-first Studio startup."""

import json
import sys
from pathlib import Path

from persianasr.config import AppConfig
from persianasr.profiles import PROFILES, readiness

if __name__ == "__main__":
    config = AppConfig(file_model_root=Path(json.loads(sys.stdin.buffer.read())))
    print(json.dumps({k: readiness(config, k) for k, p in PROFILES.items() if p.device == "cuda"}))
