# Service Contracts

## Overview
Every MAP service has a Markdown contract whose machine-checkable part is linted for consistency with the code, the data dictionary and the other contracts.

## ADDED Requirements

### Requirement: One contract per service
Each service and each event consumer SHALL have `contracts/<id>/CONTRACT.md` in format `map-contract/1` (`contracts/README.md`).

#### Scenario: Contract present and parseable
- **GIVEN** a service directory under `services/` or a consumer such as `debrief/`
- **WHEN** the linter runs
- **THEN** its contract front matter parses as YAML with the required keys
- **AND** a missing or unparseable front matter is reported as C001

### Requirement: Shared fields are defined once
Every message field SHALL reference a data-dictionary entry and agree with it on type, format, units and allowed values.

#### Scenario: Field disagrees with the dictionary
- **GIVEN** the dictionary defines `confidence` as a number with units "probability 0..1"
- **WHEN** a contract declares `confidence` as a string
- **THEN** the linter reports C003 naming the contract, message and field

#### Scenario: Allowed values come from code
- **GIVEN** a dictionary entry with `enum_from` pointing at a service's `TRANSITIONS`
- **WHEN** a state is added to `TRANSITIONS`
- **THEN** the dictionary's allowed values include it without a manual edit

### Requirement: Consumers get what they need
For every consumed message, some contract SHALL produce it, with every field the consumer requires present, of the same type and dictionary meaning, and guaranteed (required) by the producer.

#### Scenario: Detection drifts from fusion
- **GIVEN** fusion-service consumes ThreatDetected and requires `confidence` (number), `detected_at` and `location.lon`
- **WHEN** detection-service produces ThreatDetected with `confidence` as a string, `detected_at` optional and no `location.lon`
- **THEN** the linter reports C007, C008 and C006 for those fields and exits non-zero

#### Scenario: Consumed message has no producer
- **GIVEN** a consumer declares a message no contract produces
- **THEN** the linter reports C005

### Requirement: Contracts match the code
A message with sources SHALL match them: JSON Schema (fields exist, types match, schema-required fields required), pydantic models (same field set, types and required flags, read with `ast`), and route/event return dicts (same keys).

#### Scenario: Code grows a field
- **GIVEN** the task contract lists CreateTaskRequest's fields
- **WHEN** a developer adds `priority: int = 0` to `CreateTaskRequest` without updating the contract
- **THEN** the linter reports C011 "missing from contract"

### Requirement: Diagrams and tables stay honest
Mermaid sequence diagrams SHALL use only declared contracts or externals as participants and only declared messages or endpoints as labels; body field tables SHALL list exactly the front-matter fields.

#### Scenario: Diagram uses an undeclared endpoint
- **WHEN** a diagram arrow is labelled `POST /nope` and the receiver declares no such endpoint
- **THEN** the linter reports C010

#### Scenario: Table drifts from front matter
- **WHEN** a field is removed from a message table but not from the front matter
- **THEN** the linter reports C012
