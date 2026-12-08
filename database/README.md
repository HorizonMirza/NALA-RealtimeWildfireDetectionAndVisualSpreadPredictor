# NALA PostgreSQL Database

This folder contains the PostgreSQL schema and seed scripts for persisting drone patrol sessions, wildfire/smoke detections, wind vectors, and telemetry event logs.

## Quick Setup (PostgreSQL 15+)

```bash
createdb nala_db
psql -d nala_db -f schema.sql
psql -d nala_db -f seed.sql
```

## Tables
- `patrol_sessions`: Active and historical drone patrol missions, operator metadata, and GPS/altitude.
- `detections`: Normalized bounding boxes (`fire` / `smoke`), track IDs, confidence scores, and risk levels.
- `wind_readings`: Wind direction, heading degrees, wind speed (`km/h`), and spread risk classification.
- `telemetry_logs`: Timestamped operational event log backing the dashboard feed and CSV export.
