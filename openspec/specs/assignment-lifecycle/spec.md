# Assignment Lifecycle

## Overview
Normative behavior for the Assignment Service.

## ADDED Requirements

### Requirement: Assignment Ownership
The Assignment Service SHALL be the sole authority for assignment state.

#### Scenario: External request does not mutate assignment state
- **GIVEN** an assignment in REQUESTED state
- **WHEN** a non-owning service attempts a direct state write
- **THEN** the state remains REQUESTED
- **AND** only an accepted command processed by Assignment Service can change it

### Requirement: Atomic Transition
The Assignment Service SHALL persist state and event atomically.

#### Scenario: Successful assignment
- **GIVEN** an assignment in REQUESTED state
- **WHEN** a valid TransitionAssignment command to ASSIGNED is accepted
- **THEN** state becomes ASSIGNED
- **AND** a StateTransitioned event with entity type Assignment is written in the same transaction
