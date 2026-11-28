# State Transitions

## Overview
Normative behavior for auditable state transitions (Rule 4).

## ADDED Requirements

### Requirement: Atomic State Change and Event
The system SHALL persist an entity state change and its corresponding operational event atomically.

#### Scenario: Successful transition
- **GIVEN** a valid state transition request for an entity owned by the service
- **WHEN** the owning service accepts the transition
- **THEN** the authoritative state is updated
- **AND** a state-transition event matching the schema is written to the event journal
- **AND** both the state update and the event are durable before the command is acknowledged

### Requirement: Rejected Transition Produces No State Change
The system SHALL NOT change entity state when a transition is rejected.

#### Scenario: Invalid transition
- **GIVEN** a transition request that violates the entity's state machine
- **WHEN** the owning service evaluates the request
- **THEN** the entity state remains unchanged
- **AND** a rejection reason is recorded (as a log or rejection event)
- **AND** no state-transition event with a new_state is emitted
