from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.append(str(_ROOT))

from map_mcp.bootstrap import ensure_paths

ensure_paths()

from map_mcp.app import build_server

mcp = build_server()

if __name__ == "__main__":
    mcp.run()
