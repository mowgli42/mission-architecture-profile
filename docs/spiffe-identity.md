# Optional Enhancement: SPIFFE mTLS Identity

This document defines an optional, production-oriented identity layer for MAP services. The reference implementation remains fully functional without SPIFFE; the header-based `VerifiedActorContext` continues to work for local development and testing.

When enabled, SPIFFE mTLS replaces caller-supplied or header-based actor claims with a cryptographically verified workload identity.

**Production ingress rule**: A trusted gateway MUST authenticate the caller, **strip** externally supplied identity headers (`X-Verified-Actor-*`), and inject only authenticated context. Untrusted clients MUST NOT be able to forge `VerifiedActorContext` via headers. Header fallback remains local/test-only.

## 1. SPIFFE ID Naming Scheme

```
spiffe://<trust-domain>/map/<service-name>[/<instance-or-role>]
```

| Component | Rule | Example |
|-----------|------|---------|
| Trust domain | One per environment or administrative boundary | `prod.mission.example` |
| Prefix | Always `map` | — |
| Service name | Matches the service responsibility | `assignment-service`, `task-service` |
| Optional instance | Only when finer grain is required | `assignment-service/primary` |

### Concrete IDs for reference services

| Service | SPIFFE ID |
|---------|-----------|
| Assignment Service | `spiffe://prod.mission.example/map/assignment-service` |
| Task Service | `spiffe://prod.mission.example/map/task-service` |
| Debrief / Journal (if realized as a service) | `spiffe://prod.mission.example/map/debrief-service` |
| Operator / AI-agent gateway | `spiffe://prod.mission.example/map/operator-gateway` |
| MCP server, Phase B read-only (docs/mcp-spec-settlement.md D1) | `spiffe://prod.mission.example/map/mcp-reader` |

Rules:
- Every MAP service presents exactly one SPIFFE ID.
- The ID is the sole identity used for service-to-service authorization.
- Human operators and AI agents are represented by the gateway’s SPIFFE ID (or by a JWT-SVID validated at the gateway).

## 2. Authorization Policy Rules

These rules apply only after a successful mTLS handshake that validates the peer X.509-SVID against the SPIFFE trust bundle.

**Rule A — Ownership is absolute**  
Only the owning service may accept commands that mutate its authoritative data.

**Rule B — Default deny**  
Any SPIFFE ID not explicitly allowed is rejected with 403.

**Rule C — Minimal inter-service allow-list**

| Caller | Callee | Allowed operations |
|--------|--------|--------------------|
| `spiffe://…/map/operator-gateway` | Assignment Service, Task Service | All commands |
| `spiffe://…/map/debrief-service` | Assignment Service, Task Service | Read-only queries only |
| `spiffe://…/map/mcp-reader` | Assignment, Task, Platform Services | Named read ops only: `get_assignment`, `list_assignments`, `get_task`, `get_platform` |
| Assignment Service ↔ Task Service | — | None (they communicate via the shared event journal) |

**Rule D — Actor provenance in events**  
The event `actor` field MUST be populated from the verified peer identity (or the gateway-resolved principal). Never from the request body.

Example:
```json
"actor": {
  "id": "spiffe://prod.mission.example/map/operator-gateway",
  "kind": "service_account",
  "auth_method": "mtls-svid"
}
```

**Rule E — Health endpoints**  
`/health` and `/readiness` MAY be reachable without mTLS (or with a distinct monitoring identity) so infrastructure probes continue to work. All state-changing endpoints require mTLS + allow-list.

## 3. Policy files

See `policies/assignment-service.yaml` and `policies/task-service.yaml` for machine-readable versions of the allow-lists above.

## 4. Relationship to the reference implementation

- The existing `services/common/identity.py` (`VerifiedActorContext` + header fallback) remains the default.
- An optional SPIFFE adapter can later replace or extend `resolve_verified_actor` to read the peer certificate when mTLS is present.
- The AI coding skill must still instruct agents to obtain actor identity from a verified context, never from the request body.

This enhancement is optional. Enabling it strengthens Principle 3 (no untraceable operations) and Principle 5 (no unprovable debrief conclusions) for production deployments.
