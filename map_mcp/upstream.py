import json
import logging
import time
import sys
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote

import httpx

from map_mcp.errors import McpToolError
from map_mcp.limits import MAX_RESPONSE_BYTES
from map_mcp.live_config import LiveConfig

logger = logging.getLogger(__name__)

ROUTES = {
    "assignment:get": "/assignments/{assignment_id}",
    "assignment:list": "/assignments",
    "task:get": "/tasks/{task_id}",
    "platform:get": "/platforms/{platform_id}",
}

class UpstreamClient:
    def __init__(self, cfg: LiveConfig, clients: dict[str, httpx.Client] | None = None):
        self.cfg = cfg
        self.clients = clients or {}

    def _get_client(self, service: str) -> httpx.Client:
        if service in self.clients:
            return self.clients[service]
        
        base_url = getattr(self.cfg, f"{service}_url")
        if not base_url:
            raise McpToolError("UPSTREAM_NOT_CONFIGURED", f"{service} service URL not configured")
        
        verify = self.cfg.tls_ca if self.cfg.tls_ca else True
        cert = None
        if self.cfg.tls_cert and self.cfg.tls_key:
            cert = (self.cfg.tls_cert, self.cfg.tls_key)
            
        client = httpx.Client(
            base_url=base_url,
            follow_redirects=False,
            trust_env=False,
            timeout=httpx.Timeout(self.cfg.read_timeout, connect=self.cfg.connect_timeout),
            verify=verify,
            cert=cert
        )
        self.clients[service] = client
        return client

    def get(self, service: str, route_template: str, path_args: dict[str, str],
            params: dict[str, str] | None = None, correlation_id: str | None = None) -> tuple[Any, dict]:
        
        if route_template not in ROUTES:
            raise McpToolError("INTERNAL_ERROR", "Unknown route template")
            
        client = self._get_client(service)
        safe_args = {k: quote(str(v), safe="") for k, v in path_args.items()}
        path = ROUTES[route_template].format(**safe_args)
        
        corr_id = correlation_id or str(uuid.uuid4())
        req_id = str(uuid.uuid4())
        
        headers = {
            "Accept": "application/json",
            "User-Agent": "map-mcp/phase-b",
            "X-Correlation-ID": corr_id
        }

        retries = 1
        for attempt in range(retries + 1):
            try:
                # We enforce GET via client.build_request and client.send rather than client.get
                # to strictly control the method.
                req = client.build_request("GET", path, params=params, headers=headers)
                
                for h in req.headers:
                    if h.lower().startswith("x-verified-actor"):
                        raise McpToolError("INTERNAL_ERROR", "Forbidden header generated")
                        
                if req.method != "GET":
                    raise McpToolError("INTERNAL_ERROR", "Only GET is allowed")

                resp = client.send(req, stream=True)
                body = bytearray()
                try:
                    for chunk in resp.iter_bytes():
                        body.extend(chunk)
                        if len(body) > MAX_RESPONSE_BYTES:
                            raise McpToolError("RESPONSE_TOO_LARGE", f"Response exceeded {MAX_RESPONSE_BYTES} bytes")
                finally:
                    resp.close()
                
                status = resp.status_code
                print(f"req={req_id} svc={service} route='GET {route_template}' status={status}", file=sys.stderr)
                
                if status in (502, 503, 504) and attempt < retries:

                    time.sleep(0.2)
                    continue
                    
                if status == 404:
                    raise McpToolError("NOT_FOUND", "Entity not found", {"service": service, "entity_type": route_template.split(":")[0], "id": list(path_args.values())[0] if path_args else None})
                if status == 401:
                    raise McpToolError("UPSTREAM_UNAUTHENTICATED", "Unauthenticated")
                if status == 403:
                    raise McpToolError("UPSTREAM_FORBIDDEN", "Forbidden")
                if status >= 400:
                    raise McpToolError("UPSTREAM_ERROR", "Upstream error", {"service": service, "status": status})
                
                try:
                    data = json.loads(bytes(body))
                except ValueError:
                    raise McpToolError("UPSTREAM_BAD_RESPONSE", "Invalid JSON")
                    
                if not isinstance(data, dict):
                    raise McpToolError("UPSTREAM_BAD_RESPONSE", "Response not an object")
                    
                echoed = resp.headers.get("X-Correlation-ID") == corr_id
                
                read_meta = {
                    "upstream": f"{service}-service",
                    "route": f"GET {route_template}",
                    "retrieved_at": datetime.now(timezone.utc).isoformat(),
                    "mcp_request_id": req_id,
                    "correlation_id": corr_id,
                    "correlation_echoed": echoed,
                    "consistency": "point_in_time_read"
                }
                
                return data, read_meta
                
            except httpx.ConnectError:
                if attempt < retries:

                    time.sleep(0.2)
                    continue
                raise McpToolError("UPSTREAM_UNAVAILABLE", "Connection error")
            except httpx.TimeoutException:
                raise McpToolError("UPSTREAM_TIMEOUT", "Timeout")

        raise McpToolError("UPSTREAM_UNAVAILABLE", "Failed after retries")
