# MAP AI Coding Skill

## Purpose
Guides AI coding assistants (Cursor, etc.) to produce MAP-conformant code.

## Instructions for the Assistant
When implementing mission management features:

1. Always start from the OpenSpec scenarios in `openspec/`.
2. Emit events that validate against `schemas/events/`.
3. Derive state only via pure projections of the event log.
4. Include correlationId / causationId on events when available.
5. Prefer additive schema changes; never mutate historical event shapes.
6. Write or update conformance tests for any new behavior.

## Example Prompt Fragment
"Implement the CreateMission command handler according to the Mission Lifecycle OpenSpec. Emit a MissionCreated event matching the mission-event schema. Make the projection pure and deterministic."

## Status
Initial guidance. Expand with more patterns as the reference implementation solidifies.
