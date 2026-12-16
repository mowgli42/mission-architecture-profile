import os
import sys
from dataclasses import dataclass
from urllib.parse import urlparse

@dataclass(frozen=True)
class LiveConfig:
    mode: str
    assignment_url: str | None
    task_url: str | None
    platform_url: str | None
    connect_timeout: float = 2.0
    read_timeout: float = 5.0
    tls_ca: str | None = None
    tls_cert: str | None = None
    tls_key: str | None = None

    def __repr__(self) -> str:
        return f"LiveConfig(mode={self.mode!r}, assignment_url={self.assignment_url!r}, task_url={self.task_url!r}, platform_url={self.platform_url!r}, connect_timeout={self.connect_timeout}, read_timeout={self.read_timeout})"

def _float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        value = -1.0
    if not 0 < value <= 10:
        print(f"ERROR: {name} must be a number in (0, 10]; using {default}", file=sys.stderr)
        return default
    return value


def load_live_config() -> LiveConfig:
    mode = os.getenv("MAP_MCP_LIVE_MODE", "off").strip()
    if mode not in ("off", "loopback", "gateway"):
        print(f"ERROR: Invalid MAP_MCP_LIVE_MODE {mode!r}", file=sys.stderr)
        mode = "off"

    def parse_url(name: str) -> str | None:
        url = os.getenv(name)
        if not url:
            return None
        url = url.strip().rstrip("/")
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            print(f"ERROR: Invalid scheme in {name}", file=sys.stderr)
            return None
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            print(f"ERROR: URL components not allowed in {name}", file=sys.stderr)
            return None
        if mode == "loopback":
            if parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
                print(f"ERROR: Non-loopback host in {name}", file=sys.stderr)
                return None
        elif mode == "gateway":
            if parsed.scheme != "https":
                print(f"ERROR: Gateway mode requires HTTPS in {name}", file=sys.stderr)
                return None
        return url

    return LiveConfig(
        mode=mode,
        assignment_url=parse_url("MAP_MCP_ASSIGNMENT_URL") if mode != "off" else None,
        task_url=parse_url("MAP_MCP_TASK_URL") if mode != "off" else None,
        platform_url=parse_url("MAP_MCP_PLATFORM_URL") if mode != "off" else None,
        connect_timeout=_float_env("MAP_MCP_CONNECT_TIMEOUT_S", 2.0),
        read_timeout=_float_env("MAP_MCP_READ_TIMEOUT_S", 5.0),
        tls_ca=os.getenv("MAP_MCP_TLS_CA"),
        tls_cert=os.getenv("MAP_MCP_TLS_CLIENT_CERT"),
        tls_key=os.getenv("MAP_MCP_TLS_CLIENT_KEY"),
    )
