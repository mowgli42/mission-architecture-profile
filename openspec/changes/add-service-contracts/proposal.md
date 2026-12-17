# Change: add lintable service contracts

## Why
Interface agreements between services lived in Word-style ICD tables (and in prose SERVICE.md files that had already drifted from the code: settlement F7). Nothing checked that a producer emits what a consumer needs. Toby (2026-12-17, D5): contracts become lintable Markdown, and the MCP server gains read-only contract checks.

## What changes
- A contract format: `contracts/README.md`. YAML front matter is the machine-checkable source of truth; the Markdown body is for people, and its field tables are checked against the front matter.
- `contracts/data-dictionary.md`: every shared field defined once (type, format, units, allowed values, meaning, owner). Allowed values can come from code (`enum_from`).
- Contracts for assignment-, task- and platform-service (producers) and debrief-service (consumer), grounded in the pydantic models, the route return dicts, `_build_event` and `schemas/events/state-transition-event.schema.json`.
- Follow-ups, separate PRs: the linter and CI workflow; read-only MCP contract tools.

## Impact
- New capability: `service-contracts`.
- No runtime code changes.
