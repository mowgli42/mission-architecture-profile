# Service contracts

A service contract replaces the Word ICD table: one Markdown file per service that a person can read and a linter can check. It covers what the service does, how to connect to it, the messages it sends and receives (field by field), sequence diagrams, errors and compatibility rules.

The goal is system-level consistency. If a detection service emits a message that fusion or tasking needs for a decision, the linter proves every field the consumer requires is produced, with the same type, units and allowed values, and the same meaning (one data-dictionary entry).

## Layout

| Path | What |
|---|---|
| `contracts/README.md` | This format spec |
| `contracts/data-dictionary.md` | Every shared field, defined once |
| `contracts/<contract-id>/CONTRACT.md` | One contract per service or consumer |

## One rule: YAML front matter is the source of truth

Each file starts with a YAML front matter block (between `---` lines). That block is the machine-checkable contract. The Markdown below it is for people. Where the body repeats front-matter data (the field tables), the linter checks they list the same fields (rule C012), so the two can't drift.

Why front matter: it's one block per file, any YAML parser reads it, GitHub renders it as a table, and it needs no custom fence syntax.

## Contract front matter (`format: map-contract/1`)

```yaml
contract: task-service            # unique id; also the Mermaid participant name
format: map-contract/1
version: 1.0.0                    # semver of this contract
title: Task Service
kind: service                     # service (has endpoints and/or produces) | consumer (consumes only)
owner: task-service
spiffe_id: spiffe://prod.mission.example/map/task-service
policy: policies/task-service.yaml          # optional
code: services/task-service/src/task_service/main.py
state_machine: services/.../domain/state_machine.py   # optional
externals: [operator-gateway, mcp-reader]   # participants with no contract (gateways, people, tools)
transport:                        # free-form description: http / events
  http: {app: task_service.main:app, health: /health/outbox, correlation_header: X-Correlation-ID}
  events: {channel: ..., sink_env: TASK_SERVICE_SINK, delivery: at-least-once}
endpoints:
  - id: create_task
    method: POST
    path: /tasks
    policy_op: "*"                # operation checked against the policy file
    enforced: true                # false = documented but not checked by the route yet
    request: CreateTaskRequest    # message name (optional for GET)
    response: TaskCommandResult   # message name
    params: []                    # optional query params, same shape as fields
    success: 201
    errors: [401, 403, 409, 422]
    emits: StateTransitioned      # optional event message
messages:
  - name: StateTransitioned
    kind: event                   # event | request | response
    sources:                      # where the real shape lives; each is checked
      - json_schema: schemas/events/state-transition-event.schema.json
      - code_dict: services/task-service/src/task_service/main.py#_build_event
    fields:
      - {name: event_id, type: string, required: true}
      - {name: entity.type, type: string, required: true, const: Task}
      - {name: to_state, type: string, required: true, ref: transition.to}
produces: [StateTransitioned]     # event messages this contract emits
consumes:
  - message: StateTransitioned
    from: [assignment-service, task-service]   # optional; default = every producer of that message
    fields:                       # only the fields this consumer reads
      - {name: event_id, type: string, required: true}
```

### Fields

| Key | Meaning |
|---|---|
| `name` | Dotted path into the message (`actor.id`). `list[].field` is a field of each item in list `list`. |
| `type` | JSON type: `string`, `integer`, `number`, `boolean`, `object`, `array` |
| `required` | Producer side: always present. Consumer side: the consumer can't decide without it. |
| `ref` | Data-dictionary entry; defaults to `name` |
| `format`, `units`, `enum`, `const` | Optional narrowing. They must agree with the dictionary entry: same format and units, enum and const within the dictionary's allowed values. |
| `notes` | Free text |

### Sources (grounding in code)

| Source | Checked how |
|---|---|
| `json_schema: path` | Every contract field exists in the schema with the same type. `$ref` to files and `#/json/pointer` fragments is followed, and array items appear as `list[].x`. Fields the schema requires must be `required: true`; an object is implied by its listed children. `const` must match the schema's `const` where the schema has one. Add `under: actor` to check only the fields below `actor.` against a schema for that object. |
| `pydantic: path#Class` | Read with `ast`, never imported. The contract's field set equals the model's, with the same type, and `required` matches (no default, or `Field(...)`). |
| `code_dict: path#func[,func]` | Read with `ast`. Every `return` of each function must be a dict literal; its keys, including nested dict literals (`transition.reason`) and list-comprehension items (`list[].x`), must equal the contract's fields. A value that is a call or variable (`actor.to_event_actor()`) is opaque: its sub-fields need another source, e.g. `json_schema` with `under`. |

A contract may promise more than its schema: if the code always sends a field the schema calls optional, mark it `required: true`; a `const` the schema doesn't constrain is allowed. It may never promise less.

## Data dictionary front matter

```yaml
dictionary: map
format: map-contract/1
version: 1.0.0
fields:
  event_id: {type: string, format: uuid, meaning: "...", owner: "..."}
  task_status: {type: string, meaning: "...", owner: task-service,
                enum_from: "services/task-service/src/task_service/domain/state_machine.py#TRANSITIONS"}
  confidence: {type: number, units: "probability 0..1", meaning: "...", owner: detection-service}
```

`enum` lists allowed values inline. `enum_from` takes them from code instead: `path.py#NAME` (keys of a dict, or items of a list or tuple, read with `ast`) or `path.json#/json/pointer`.

## Body sections

Use these headings, in this order:

1. **Purpose.** What the service owns and decides.
2. **How to connect.** Transport, endpoints, identity (SPIFFE), authorization, health, correlation.
3. **Endpoints.** One table row per endpoint.
4. **Messages.** One `### Message: <name>` heading per message (`### Consumes: <name>` for consumed messages), each with a table whose columns are `Field | Type | Required | Dictionary ref | Notes`.
5. **Sequence diagrams.** At least one Mermaid `sequenceDiagram` for a service.
6. **Errors.**
7. **Versioning and compatibility.**
8. **Known gaps.** Where the code differs from older docs, so the contract doesn't promise it.

## Mermaid rules

- Participants are contract ids or `externals`, declared as `participant X as <name>` or `participant <name>`.
- A request arrow (`->>`, `->`) is labelled with a message name, or `METHOD /path` for an endpoint the receiver declares.
- A reply arrow (`-->>`, `-->`) is labelled `<status> [<message>]`.
- An async arrow (`-)`, `--)`) is labelled with an event message the sender produces.

## Lint rules

| Rule | Fails when |
|---|---|
| C001 | Front matter missing, not YAML, or missing required keys |
| C002 | A field references no dictionary entry |
| C003 | A field's type or format disagrees with its dictionary entry |
| C004 | An enum or const value is outside the dictionary's allowed values, or units disagree |
| C005 | A consumed message has no producer (or a named `from` contract doesn't produce it) |
| C006 | A field the consumer reads is missing from the producer's message |
| C007 | A consumer field's type differs from the producer's |
| C008 | The consumer requires a field the producer doesn't guarantee |
| C009 | A Mermaid participant isn't a contract or declared external |
| C010 | A Mermaid arrow uses an undeclared message or endpoint |
| C011 | A message disagrees with its source (JSON Schema, pydantic model, code dict) |
| C012 | A body table doesn't list each front-matter field exactly once, with the same type and required flag |
| C013 | An `enum_from` source can't be read |
| C014 | An endpoint names an unknown message, or `produces` names a non-event message |

Run it with `python scripts/lint_contracts.py` (added with the linter PR). It exits 1 with one line per finding: `path: RULE: message`.
