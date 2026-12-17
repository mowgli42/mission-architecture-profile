# mission-architecture-profile

Opinionated implementation architecture (MAP) for observable, stateful, auditable mission management systems. Defines service patterns, state models, event contracts, and reference Python/FastAPI services.
Stack: Python + FastAPI + JSON Schema + OpenSpec.
Posture: graham-bell (created 2026-11-28, age <30d).
Shared health pack lives in `.cursor/skills/` and `.cursor/rules/` — follow those for [Health] work.

## Commands

- Dev: `uvicorn services.assignment_service.src.assignment_service.main:app --reload` (or equivalent for task-service; see SERVICE.md)
- Test: `pytest tests/`
- Lint / typecheck: none configured (add ruff/mypy if needed)
- Demo: local reference services + debrief reconstruction (no Vercel)
- Contracts: `python scripts/lint_contracts.py` (format: `contracts/README.md`)
- Secrets: `bash scripts/scan-secrets.sh .` (add scripts/scan-secrets.sh + workflow if missing)

## Hard prohibitions

- Do not commit private keys, `*-key.pem`, `*.key`, `.env` secrets, or `BEGIN … PRIVATE KEY` blobs. Generate credentials locally; gitignore them. Public certs may stay.
- Do not invent service routes or event schemas that are not in `schemas/` or OpenSpec. Update contracts first.
- Do not rewrite OpenSpec / Gherkin-style scenarios to match a hoped-for future. Update them only when code already changed.
- Do not drop correlation IDs or event journaling on state transitions.
- MCP (`mcp/`, `docs/mcp-server.md`, `docs/mcp-spec-settlement.md`): Phase A is read-only and built. Build Phase B live reads only per `docs/mcp-build-spec-phase-b.md` (opt-in `MAP_MCP_LIVE_MODE`, GET-only, no identity headers). Do not build Phase C commands until gates G1–G10 in the settlement doc hold. Keep `mcp/` free of `__init__.py` (it would shadow the `mcp` SDK); put code in `map_mcp/`. Never copy `TRANSITIONS` tables, serve arbitrary file paths, or set `X-Verified-Actor-*` headers.

## Verify by change type

| Change | Check |
| --- | --- |
| API / FastAPI | `pytest tests/` + curl of touched command/query route |
| Spec / schema | matching OpenSpec scenario still true + JSON Schema validates |
| Debrief / reconstruction | run debrief/reconstruct.py on sample journal |
| MCP server | `pytest tests/mcp_server` + `python mcp/server.py` from repo root with `PYTHONPATH` unset; matching scenario in `openspec/specs/mcp-server/spec.md` |
| Service models / routes / events / schemas / `contracts/` | `python scripts/lint_contracts.py` exits 0 + `pytest tests/contracts`; update the contract in the same PR |
| Secrets / TLS | `bash scripts/scan-secrets.sh .` passes (once present) |

## Source of truth

- Behavior: OpenSpec (`openspec/specs/`) + Gherkin-style scenarios in the specs
- Remaining work: GitHub issues + deliverables table in README
- Demo evidence: docs/ + reference-service stubs
- Health bar: do not duplicate `SUCCESS_CRITERIA.md` here

## House vocabulary

- MAP — Mission Architecture Profile (this repo). Do not write "OMS" as if it is the same.
- Authoritative current state — each service owns its live entity state.
- Event log / journal — append-only authoritative record of historical changes and decisions; reconstruct history from validated events (+ snapshots). Do not treat either "database only" or "journal only" as the whole story — see MMA-001 Rule 7.
- Mission thread — cross-service operational behavior (MMA-002); a service is not done until it contributes correctly to the thread it claims to support.

## Borrowed patterns

- Hard prohibitions + verify-by-change-type from ossrules.md FastAPI patterns (airflow / browser-use style) — fits reference services and contract-first design.
