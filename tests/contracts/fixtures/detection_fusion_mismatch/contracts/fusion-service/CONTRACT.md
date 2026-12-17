---
contract: fusion-service
format: map-contract/1
version: 1.0.0
title: Fusion Service
kind: consumer
owner: fusion-service
externals: []
endpoints: []
messages: []
produces: []
consumes:
- message: ThreatDetected
  fields:
  - name: threat_id
    type: string
    required: true
  - name: detected_at
    type: string
    required: true
  - name: confidence
    type: number
    required: true
    notes: weights the track update
  - name: threat_class
    type: string
    required: true
  - name: location.lat
    type: number
    required: true
  - name: location.lon
    type: number
    required: true
  - name: sensor_id
    type: string
    required: false
- message: ThreatAssessed
  fields:
  - name: threat_id
    type: string
    required: true
---

<!-- Test fixture for scripts/lint_contracts.py. Format: contracts/README.md -->

# Fusion Service (fixture)

Fuses detections into tracks; needs a numeric confidence and a full position to decide.

## 4. Messages

### Consumes: ThreatDetected

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `threat_id` | string | yes | `threat_id` |  |
| `detected_at` | string | yes | `detected_at` |  |
| `confidence` | number | yes | `confidence` | weights the track update |
| `threat_class` | string | yes | `threat_class` |  |
| `location.lat` | number | yes | `location.lat` |  |
| `location.lon` | number | yes | `location.lon` |  |
| `sensor_id` | string | no | `sensor_id` |  |

### Consumes: ThreatAssessed

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `threat_id` | string | yes | `threat_id` |  |
