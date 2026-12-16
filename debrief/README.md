# Reference Mission Reconstruction and Debriefing

Implementation that can:

1. Ingest a mission event stream (shared journal)
2. Reconstruct entity state deterministically (order-independent input)
3. Deduplicate by `event_id` and report version gaps / missing fields
4. Support as-of historical reconstruction
5. Keep analytical commentary separate from recorded facts (Principle 5)

## API

- `reconstruct_from_events(events, as_of=None) -> DebriefReport`
- `reconstruct_from_journal(journal, correlation_id=None, as_of=None) -> DebriefReport`

`DebriefReport.evidence` MUST be consulted: if `evidence.incomplete` is true, do not treat the reconstruction as a complete history.

## Status

Core reconstruction guarantees implemented in `reconstruct.py`. Rich human-readable debrief report generator still thin.
