# Mission Thread

## Overview
Cross-service behaviors required for MAP mission-management conformance (MMA-002). Level 3 conformance: independently implemented services collectively support reconstructable mission workflows.

## ADDED Requirements

### Requirement: Cross-service resource status propagation
When a resource availability change is accepted by its owning service, dependent assignments and tasks MUST be evaluable from the shared operational event history, and mission-level consumers MUST be able to observe the resulting chain via correlation/causation identifiers.

#### Scenario: Reconstruct mission activity after a resource status change
- **GIVEN** an active mission
- **AND** the mission has multiple assigned resources
- **AND** tasks have dependencies on those resources
- **AND** all participating services maintain auditable events using the canonical event envelope
- **WHEN** a resource availability change is accepted
- **THEN** the owning service records the state transition
- **AND** the corresponding event is durably published
- **AND** dependent services can consume the event without becoming owners of the resource state
- **AND** affected assignments and tasks can be evaluated from recorded events
- **AND** the event history preserves the complete causal chain via correlation_id and causation_id
- **WHEN** the mission is subsequently reconstructed
- **THEN** the original resource state is identifiable
- **AND** the availability change is identifiable
- **AND** the resulting task and assignment changes are identifiable
- **AND** missing historical information is explicitly reported in reconstruction evidence when gaps exist

### Requirement: Distinguish AI recommendation from authorized decision
AI-generated recommendations MUST remain distinguishable from human-approved determinations and system-executed actions in the operational event record.

#### Scenario: Recommendation does not become authorization by acceptance alone
- **GIVEN** an event with provenance.fact_kind equal to ai_recommendation
- **WHEN** a downstream service accepts the message for consideration
- **THEN** the system MUST NOT treat that acceptance alone as an authorized decision
- **AND** any authorized determination MUST be recorded as a separate auditable transition with appropriate provenance
