# Task Lifecycle

## Overview
Normative behavior for the Task Service.

## ADDED Requirements

### Requirement: Task State Machine
The Task Service SHALL only allow the defined transitions.

#### Scenario: Valid progression
- **GIVEN** a task in PLANNED state
- **WHEN** successive valid transitions are applied (PLANNED → ASSIGNED → ACCEPTED → IN_PROGRESS → COMPLETED)
- **THEN** each transition produces an auditable event
- **AND** invalid jumps are rejected without state change

### Requirement: Blocking Condition
The Task Service SHALL support temporary blocking.

#### Scenario: Block and resume
- **GIVEN** a task in IN_PROGRESS
- **WHEN** a transition to BLOCKED is accepted with a reason
- **THEN** state becomes BLOCKED
- **AND** a subsequent transition back to IN_PROGRESS is allowed once the condition is cleared
