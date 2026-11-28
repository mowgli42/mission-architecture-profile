# Reference Service Implementation

Opinionated reference implementation of a MAP-conformant mission management service.

## Intended Stack
- Python 3.12+
- FastAPI for the service boundary
- In-memory or SQLite event store for the reference (production can swap the store)
- Pure projection functions for state reconstruction

## Structure (planned)
```
reference-service/
├── app/
│   ├── main.py
│   ├── commands/
│   ├── events/
│   ├── projections/
│   └── store.py
├── tests/
└── pyproject.toml
```

## Status
Stub. Implementation will follow the OpenSpec scenarios and JSON Schemas.
