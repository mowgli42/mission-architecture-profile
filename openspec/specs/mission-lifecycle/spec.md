# Mission Lifecycle

## Overview
Defines the observable behavior of the mission aggregate lifecycle.

## ADDED Requirements

### Requirement: Mission Creation
The system SHALL create a mission in Draft state when a valid CreateMission command is accepted.

#### Scenario: Successful creation
- **GIVEN** no existing mission with the supplied missionId
- **WHEN** a CreateMission command is accepted
- **THEN** a MissionCreated event is emitted
- **AND** the projected state is Draft

### Requirement: State Transitions via Events
The system SHALL only change mission state as a result of processing a corresponding domain event.

#### Scenario: Transition to Planned
- **GIVEN** a mission in Draft state
- **WHEN** a MissionPlanned event is applied
- **THEN** the projected state becomes Planned

### Requirement: Reconstruction from Event Log
The system SHALL be able to reconstruct any historical mission state solely from its ordered event stream.

#### Scenario: Full replay
- **GIVEN** a complete ordered event stream for a mission
- **WHEN** the stream is replayed by the reconstruction implementation
- **THEN** the resulting state matches the state that would have been observed at the end of the original stream
- **AND** intermediate states can be obtained by replaying prefixes of the stream
