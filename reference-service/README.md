# Reference Service (redirect)

The canonical MAP reference implementations live under `services/`:

```text
services/
  common/                 # outbox dispatcher, identity, schema validation, state machines
  assignment-service/     # create + transition + versioned state + outbox
  task-service/           # create + transition + versioned state + outbox
  platform-service/       # platform availability create + transition
```

Do not add a parallel `reference-service/app/` tree. Extend the services above (or add a sibling under `services/`) using the same anatomy.

See also:

- `IMPLEMENTATION-README.md`
- `services/README.md`
- `docs/MMA-001-principles.md` / `docs/MMA-002-mission-thread-architecture.md`
