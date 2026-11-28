# Acceptance Test Status

The acceptance criterion for MAP is:

> An AI agent can create a new service that generates auditable events, passes the conformance suite, and produces a reconstructable mission history without inventing its own architecture.

## Current coverage

| Requirement | Status | Evidence |
|-------------|--------|----------|
| Emits schema-valid events | Satisfied | OutboxDispatcher + schema validator |
| Atomic state + event | Satisfied | Reference service repositories |
| Survives crashes / poison messages | Satisfied | Outbox recovery + dead-letter tests |
| Cross-service reconstruction | Satisfied | SharedEventJournal + three-service meta-test |
| No architecture invention required | Satisfied | platform-service scaffold + meta-test |
| Actor from verified context | Partial | VerifiedActorContext + optional SPIFFE docs |

## Meta-test

`tests/conformance/test_three_service_scaffold.py` creates events from three services (task, assignment, and a scaffolded platform service), merges them through the shared journal, and asserts a correct causal timeline and reconstructed state.

Run with:

```bash
pytest tests/conformance/test_three_service_scaffold.py -v
```

This test is the executable form of the acceptance criterion.
