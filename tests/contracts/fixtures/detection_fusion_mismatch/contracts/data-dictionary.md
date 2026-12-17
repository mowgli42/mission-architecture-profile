---
dictionary: fixture
format: map-contract/1
version: 1.0.0
fields:
  threat_id:
    type: string
    meaning: Unique id of a detected threat.
    owner: detection-service
  detected_at:
    type: string
    meaning: When the sensor detected the threat, UTC.
    owner: detection-service
    format: date-time
  confidence:
    type: number
    meaning: Detector confidence that the threat is real.
    owner: detection-service
    units: probability 0..1
  threat_class:
    type: string
    meaning: Coarse threat category.
    owner: detection-service
    enum:
    - air
    - surface
    - subsurface
    - unknown
  location.lat:
    type: number
    meaning: Latitude of the detection, WGS-84.
    owner: detection-service
    units: deg
  location.lon:
    type: number
    meaning: Longitude of the detection, WGS-84.
    owner: detection-service
    units: deg
  sensor_id:
    type: string
    meaning: Sensor that produced the detection.
    owner: detection-service
---

<!-- Test fixture for scripts/lint_contracts.py. Format: contracts/README.md -->

# Fixture data dictionary

| Name | Type | Meaning |
|---|---|---|
| `threat_id` | string | Unique id of a detected threat. |
| `detected_at` | string | When the sensor detected the threat, UTC. |
| `confidence` | number | Detector confidence that the threat is real. |
| `threat_class` | string | Coarse threat category. |
| `location.lat` | number | Latitude of the detection, WGS-84. |
| `location.lon` | number | Longitude of the detection, WGS-84. |
| `sensor_id` | string | Sensor that produced the detection. |
