import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def ensure_paths() -> None:
    paths = [
        ROOT,
        ROOT / "services/assignment-service/src",
        ROOT / "services/task-service/src",
        ROOT / "services/platform-service/src",
    ]
    for p in paths:
        sp = str(p)
        if sp not in sys.path:
            sys.path.append(sp)
