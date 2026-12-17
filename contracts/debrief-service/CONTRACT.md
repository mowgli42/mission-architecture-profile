---
contract: debrief-service
format: map-contract/1
version: 1.0.0
title: Debrief / Journal
kind: consumer
owner: debrief-service
spiffe_id: spiffe://prod.mission.example/map/debrief-service
code: debrief/reconstruct.py
externals: []
transport:
  events:
    channel: reads the JSONL sinks of the producing services (SharedEventJournal)
    delivery: at-least-once; dedupes by event_id
endpoints: []
messages: []
produces: []
consumes:
- message: StateTransitioned
  from:
  - assignment-service
  - platform-service
  - task-service
  fields:
  - name: event_id
    type: string
    required: true
    notes: dedupe key
  - name: occurred_at
    type: string
    required: true
    notes: sort key; parsed as ISO-8601
  - name: entity.type
    type: string
    required: true
    notes: falls back to legacy entity_type, else Unknown
  - name: entity.id
    type: string
    required: true
    notes: falls back to legacy entity_id, else unknown
  - name: transition.to
    type: string
    required: true
    notes: falls back to legacy new_state / to_state, else UNKNOWN
  - name: producer
    type: string
    required: false
    notes: falls back to source_service / service
  - name: version
    type: integer
    required: false
    notes: used for version-gap evidence when it is an int
  - name: causation_id
    type: string
    required: false
    notes: causal-chain evidence
  - name: correlation_id
    type: string
    required: false
    notes: journal filter
---

<!-- Machine-checked: the YAML front matter is the source of truth; the tables below must list the same fields (lint rule C012). Format: contracts/README.md -->

# Debrief / Journal contract (consumer)

## 1. Purpose

Reconstructs entity state and a causal timeline from the services' event streams, for debriefing (`debrief/`). It owns no operational truth and keeps commentary separate from recorded facts (Principle 5). It is a library today; `spiffe://prod.mission.example/map/debrief-service` is reserved for when it runs as a service.

## 2. How to connect

| Item | Value |
|---|---|
| Transport | Reads the producers' JSONL sinks through `debrief.journal.SharedEventJournal`; no network API. |
| Identity | `spiffe://prod.mission.example/map/debrief-service`: read-only queries on the task and assignment services (`policies/`). |
| Delivery | At-least-once; dedupes by `event_id` and orders by (`occurred_at`, `event_id`). |

## 3. Endpoints

None.

## 4. Messages

### Consumes: StateTransitioned

From assignment-service, platform-service and task-service. "Required" means debrief cannot reconstruct state without the field; optional fields are used when present. Code: `debrief/reconstruct.py`, `debrief/journal.py`.

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `event_id` | string | yes | `event_id` | dedupe key |
| `occurred_at` | string | yes | `occurred_at` | sort key; parsed as ISO-8601 |
| `entity.type` | string | yes | `entity.type` | falls back to legacy entity_type, else Unknown |
| `entity.id` | string | yes | `entity.id` | falls back to legacy entity_id, else unknown |
| `transition.to` | string | yes | `transition.to` | falls back to legacy new_state / to_state, else UNKNOWN |
| `producer` | string | no | `producer` | falls back to source_service / service |
| `version` | integer | no | `version` | used for version-gap evidence when it is an int |
| `causation_id` | string | no | `causation_id` | causal-chain evidence |
| `correlation_id` | string | no | `correlation_id` | journal filter |

## 5. Sequence diagrams

```mermaid
sequenceDiagram
    participant TS as task-service
    participant AS as assignment-service
    participant PS as platform-service
    participant DJ as debrief-service
    TS-)DJ: StateTransitioned
    AS-)DJ: StateTransitioned
    PS-)DJ: StateTransitioned
```

## 6. Errors

Malformed events are not rejected: missing fields fall back as noted above and are reported as evidence gaps (`DebriefReport.evidence`). Callers must check `evidence.incomplete`.

## 7. Versioning and compatibility

- Tolerates unknown fields. A producer change that drops or retypes a required field above is breaking for this consumer; the linter fails it.

## 8. Known gaps (not contract promises)

- The legacy fallbacks (`entity_id`, `new_state`, `source_service`) are not produced by any current service and aren't part of this contract.
