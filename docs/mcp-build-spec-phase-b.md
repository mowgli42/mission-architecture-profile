# MCP Server — Phase B Build Spec (live reads)

**Target**: Python 3.13, `mcp` SDK 1.x, `httpx`. Builds on `docs/mcp-build-spec.md` (Phase A). Design: `docs/mcp-server.md` §14. Settlement: `docs/mcp-spec-settlement.md`.
**Do not** edit `services/**` (except the P4 `X-Correlation-ID` echo middleware in `services/common/fastapi_integration.py`), `schemas/**`, `debrief/**`, `policies/**`. Do not add routes or event types. The only new header is `X-Correlation-ID` (D2). Do not copy `TRANSITIONS`. Keep `mcp/` free of `__init__.py`.

## 0. Prerequisites

| ID | Item | Blocks |
|---|---|---|
| — | `httpx` is already in `requirements.txt` (`httpx>=0.27,<1`) | build |
| — | Phase A merged (yes) | build |
| B-local | None else. Build against loopback reference services. | — |
| B1–B4 | Production mode: `spiffe://prod.mission.example/map/mcp-reader` in policies (D1), P1 policy fix, P2 named read ops on GET routes, P4 header echo (settlement §5) | **production use only** |

Until B1–B4 close, docs and README must label `gateway` mode "not production-ready: service GET routes are unauthenticated and `policy.py` shadows `*`".

## 1. File layout

```
map_mcp/
  live_config.py     # env parsing/validation -> LiveConfig
  upstream.py        # UpstreamClient (GET-only wrapper), error mapping
  live_tools.py      # pure tool functions (no SDK imports)
  errors.py          # add codes (below)
  limits.py          # add constants (below)
  app.py             # register live tools iff cfg.mode != "off"
tests/mcp_server/
  conftest.py        # service-env fixture + app factories
  test_live_config.py  test_upstream_client.py
  test_live_tools.py   test_live_inprocess_services.py  test_live_registration.py
openspec/specs/mcp-server/spec.md   # Phase B section
mcp/README.md                       # live-mode section
```

## 2. Config (`live_config.py`)

| Env | Values / default | Rule |
|---|---|---|
| `MAP_MCP_LIVE_MODE` | `off` (default) \| `loopback` \| `gateway` | other → startup config error to stderr; the server then runs as mode `off` |
| `MAP_MCP_ASSIGNMENT_URL`, `MAP_MCP_TASK_URL`, `MAP_MCP_PLATFORM_URL` | base URL, no default | per-service; unset service → `UPSTREAM_NOT_CONFIGURED` on use |
| `MAP_MCP_CONNECT_TIMEOUT_S` | 2 | |
| `MAP_MCP_READ_TIMEOUT_S` | 5 | total wall limit 10 s |
| `MAP_MCP_TLS_CA`, `MAP_MCP_TLS_CLIENT_CERT`, `MAP_MCP_TLS_CLIENT_KEY` | file paths, optional | gateway mode; paths only; never logged or served; never committed (`AGENTS.md`) |

URL rules: scheme `http`/`https` only; no userinfo, query or fragment; strip trailing `/`. `loopback`: host ∈ {`127.0.0.1`,`localhost`,`::1`}, else config error. `gateway`: scheme must be `https`. These env names are MCP configuration, not repo contracts.
`LiveConfig` is a frozen dataclass. `repr` never prints cert paths.

## 3. HTTP client (`upstream.py`)

```python
class UpstreamClient:
    def __init__(self, cfg: LiveConfig, clients: dict[str, httpx.Client] | None = None): ...
    def get(self, service: str, route_template: str, path_args: dict[str, str],
            params: dict[str, str] | None = None) -> tuple[Any, dict]:   # (json, read_meta)
```

- `clients` injection is for tests: one `httpx.Client` per service (a `TestClient` or a `MockTransport` client), with relative paths. Real clients are built from `cfg` with `follow_redirects=False`, `trust_env=False`, timeouts above, and optional `verify`/`cert`.
- Only method `GET`. A wrapper-level assert raises `INTERNAL_ERROR` on any other method.
- Headers sent: `Accept: application/json`, `User-Agent: map-mcp/phase-b`, `X-Correlation-ID: <correlation_id>` (D2). Any header name starting `x-verified-actor` (case-insensitive) raises. No `Authorization`.
- Fixed templates (`ROUTES`): `assignment:get` → `/assignments/{assignment_id}`; `assignment:list` → `/assignments`; `task:get` → `/tasks/{task_id}`; `platform:get` → `/platforms/{platform_id}`. Path args are `quote(v, safe="")`.
- Body read is capped at `MAX_RESPONSE_BYTES` (stream and abort) → `RESPONSE_TOO_LARGE`.
- Retry: GET only, **one** retry on connect error or 502/503/504, 0.2 s delay. Otherwise none.
- `read_meta = {"upstream":"<service>-service","route":"GET <template>","retrieved_at":<UTC iso>,"mcp_request_id":<uuid4>,"correlation_id":<sent value>,"correlation_echoed":<bool: response header equals sent value>,"consistency":"point_in_time_read"}`. Log `mcp_request_id`, service, route, status to stderr. Never log bodies.

## 4. Limits (`limits.py` additions)

| Constant | Value |
|---|---|
| `MAX_RESPONSE_BYTES` | 1_048_576 |
| `LIST_DEFAULT_LIMIT` / `LIST_MAX_LIMIT` | 100 / 500 |
| `MAX_ID_LEN` | 128 (non-empty, no control chars) |

## 5. Error codes (add to `errors.py`)

| Code | Trigger |
|---|---|
| `UPSTREAM_NOT_CONFIGURED` | mode on but service URL unset |
| `NOT_FOUND` | 404 (`details`: service, entity_type, id) |
| `UPSTREAM_UNAUTHENTICATED` | 401 |
| `UPSTREAM_FORBIDDEN` | 403 |
| `UPSTREAM_UNAVAILABLE` | connect/DNS/TLS error |
| `UPSTREAM_TIMEOUT` | timeout |
| `UPSTREAM_BAD_RESPONSE` | non-JSON, not an object, missing keys, id mismatch |
| `UPSTREAM_ERROR` | other 4xx (incl. 422) and 5xx; `details`: service, status |
| `RESPONSE_TOO_LARGE` | body over cap |

Details never include upstream body text or headers (they may contain actor ids).
Never mapped by parsing `detail` strings.

## 6. Tool signatures (`live_tools.py`, all `@safe_tool`)

| # | Signature | Success shape |
|---|---|---|
| 12 | `get_assignment(assignment_id: str) -> dict` | `{"ok":True,"service":"assignment","entity_type":"Assignment","record":{…upstream verbatim…},"read":{…}}` |
| 13 | `list_assignments(asset_id: str \| None = None, limit: int = 100) -> dict` | `{"ok":True,"service":"assignment","records":[…],"count":int,"limit":int,"truncated":bool,"read":{…}}` |
| 14 | `get_task(task_id: str) -> dict` | as #12, `entity_type:"Task"` |
| 15 | `get_platform(platform_id: str) -> dict` | as #12, `entity_type:"Platform"` |
| 16 | `preflight_transition(service_name: str, entity_id: str, target_state: str) -> dict` | `{"ok":True,"advisory":True,"service":…,"entity_id":…,"current_state":str,"current_version":int,"target_state":…,"valid":bool,"reason_code":None\|"NOT_ALLOWED"\|"UNKNOWN_CURRENT_STATE"\|"UNKNOWN_TARGET_STATE","reason":str\|None,"allowed_targets":[…],"read":{…},"note":"Advisory only; the owning service decides."}` |
| 17 | `get_live_config() -> dict` | `{"ok":True,"mode":…,"services":{"assignment":{"configured":bool,"host":str\|None},…},"limits":{…}}` |

Rules:
- Tools #12–#16 take an optional final parameter `correlation_id: str | None = None`. If given it must be 1..128 chars of `[A-Za-z0-9._:-]` (else `INVALID_INPUT`) and is sent as-is; if omitted a uuid4 is generated per call (D2).
- IDs validated by `check_id` (1..128, no control chars) → `INVALID_INPUT`.
- Upstream record shape check: object with `<entity>_id` equal to the requested id, `status` (str), `version` (int); extra fields passed through untouched. The upstream field is `status` (not `state`); `preflight_transition` uses `record["status"]` as the current state. `list` checks each item is an object with `status` and `version`.
- `GET /assignments` responds `{"assignments": [...]}`; `records` is that array. Each item has `assignment_id`, `task_id`, `asset_id`, `status`, `version`, `updated_at`.
- `list_assignments`: `limit` clamp 1..`LIST_MAX_LIMIT` (out of range → `INVALID_INPUT`). `asset_id` is passed as a query param, validated as an ID. `truncated=true` if upstream returned more than `limit`. Order is upstream order.
- `preflight_transition` reuses Phase A `validate_transition` logic (imported, not reimplemented) after one `get`. It never POSTs.
- `get_live_config` makes no network call and never returns paths or full URLs (host only).
- `app.py`: `cfg = load_live_config()`; if `cfg.mode != "off"`, register #12–#17. Registration reads no files and opens no sockets. Resources and prompts are unchanged.

## 7. Timeouts and size summary
Connect 2 s, read 5 s, wall 10 s. Response ≤ 1 MiB. List ≤ 500 records returned. One GET retry. No redirects.

## 8. Tests (`tests/mcp_server/`; no external network)

| File | Covers |
|---|---|
| `conftest.py` | Session fixture sets `ASSIGNMENT_SERVICE_DB`, `TASK_SERVICE_DB`, `PLATFORM_SERVICE_DB` and the `*_SINK` env to a tmp dir **before** importing service modules (F12). Factories call `create_app(db_path=tmp, sink=JsonlFileSink(tmp/…jsonl))` and wrap them in `TestClient`. Seeding POSTs happen in **test code** only, with the operator-gateway id header from `policies/`. |
| `test_live_config.py` | defaults off; invalid mode; loopback host check; https required for gateway; URL with userinfo rejected; `repr` has no cert paths |
| `test_upstream_client.py` | `MockTransport`: 200, 404→NOT_FOUND, 401, 403, 422→UPSTREAM_ERROR, 500, connect error, timeout, non-JSON, non-object, oversized, redirect not followed; one retry on 503 then success; GET-only assertion; forbidden header assertion; id quoting (`../x`, `a/b`, `%2e`); no `Authorization` sent |
| `test_live_tools.py` | each tool via fake client: shapes, `read` metadata, id mismatch → BAD_RESPONSE, list limit/truncated, preflight valid/invalid/unknown states, never calls POST |
| `test_live_inprocess_services.py` | real assignment/task/platform apps through `TestClient`: seed via POST, then each tool matches the stored record; 404 path; preflight advances after a seeded transition and shows the new `current_version` |
| `test_live_registration.py` | mode `off` → tool list identical to Phase A; mode on → 6 extra tools; no tool has an `actor` parameter; grep: no `X-Verified-Actor` and no `TRANSITIONS =` in `map_mcp/`; `socket` use only through httpx |
| existing | Phase A tests still pass |

Real-socket loopback tests are optional and must bind `127.0.0.1` ephemeral ports.

## 9. Acceptance checklist
- [ ] Default start (no env) exposes exactly the Phase A tools.
- [ ] `loopback` mode serves tools #12–#17 against reference services.
- [ ] GET-only; no identity headers; no redirects; no URL/path arguments.
- [ ] Every upstream failure maps per §5; no body echo; no traceback.
- [ ] Limits and timeouts enforced; list truncation reported.
- [ ] `read` metadata on every success; nothing cached.
- [ ] No `TRANSITIONS` copy in `map_mcp/`.
- [ ] `pytest tests/mcp_server` passes with no external network.
- [ ] `mcp/README.md` and the OpenSpec Phase B scenarios updated; `AGENTS.md` MCP rule already covers Phase B.
- [ ] `gateway` mode labelled non-production until B1–B4 (settlement §5).
