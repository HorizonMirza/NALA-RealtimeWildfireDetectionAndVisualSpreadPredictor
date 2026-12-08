-- NALA — Early Wildfire & Smoke Detection System
-- PostgreSQL Database Schema (PostgreSQL 15+)

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Patrol Sessions (Drone missions)
CREATE TABLE IF NOT EXISTS patrol_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    drone_callsign VARCHAR(64) NOT NULL DEFAULT 'DRONE PATROL 04',
    operator_name VARCHAR(64) NOT NULL DEFAULT 'OP: MIRZA',
    feed_mode VARCHAR(16) NOT NULL CHECK (feed_mode IN ('live', 'offline')),
    model_name VARCHAR(64) DEFAULT 'pending-model',
    altitude_meters INTEGER NOT NULL DEFAULT 120,
    latitude DOUBLE PRECISION NOT NULL DEFAULT -6.2140,
    longitude DOUBLE PRECISION NOT NULL DEFAULT 106.8451,
    status VARCHAR(24) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused', 'completed')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMPTZ
);

-- 2. Detection Events (Fire & Smoke bounding boxes)
CREATE TABLE IF NOT EXISTS detections (
    id BIGSERIAL PRIMARY KEY,
    session_id UUID NOT NULL REFERENCES patrol_sessions(id) ON DELETE CASCADE,
    track_id VARCHAR(32) NOT NULL,
    class_type VARCHAR(16) NOT NULL CHECK (class_type IN ('fire', 'smoke')),
    confidence REAL NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    bbox_x REAL NOT NULL,
    bbox_y REAL NOT NULL,
    bbox_width REAL NOT NULL,
    bbox_height REAL NOT NULL,
    risk_level VARCHAR(16) NOT NULL DEFAULT 'HIGH' CHECK (risk_level IN ('LOW', 'MODERATE', 'HIGH', 'EXTREME')),
    detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_detections_session_time
    ON detections (session_id, detected_at DESC);

CREATE INDEX IF NOT EXISTS idx_detections_class_type
    ON detections (class_type);

-- 3. Wind Vector & Spread Risk Readings
CREATE TABLE IF NOT EXISTS wind_readings (
    id BIGSERIAL PRIMARY KEY,
    session_id UUID NOT NULL REFERENCES patrol_sessions(id) ON DELETE CASCADE,
    direction_label VARCHAR(4) NOT NULL CHECK (direction_label IN ('N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW')),
    heading_degrees INTEGER NOT NULL CHECK (heading_degrees >= 0 AND heading_degrees < 360),
    speed_kmh REAL NOT NULL CHECK (speed_kmh >= 0),
    spread_risk VARCHAR(16) NOT NULL CHECK (spread_risk IN ('LOW', 'MODERATE', 'HIGH', 'EXTREME')),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_wind_readings_session_time
    ON wind_readings (session_id, recorded_at DESC);

-- 4. Telemetry Event Log (Feeds Right Column Log & CSV Export)
CREATE TABLE IF NOT EXISTS telemetry_logs (
    id BIGSERIAL PRIMARY KEY,
    session_id UUID NOT NULL REFERENCES patrol_sessions(id) ON DELETE CASCADE,
    severity VARCHAR(16) NOT NULL CHECK (severity IN ('fire', 'smoke', 'info')),
    confidence REAL,
    sector VARCHAR(32) DEFAULT 'B4',
    message TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_telemetry_logs_session_time
    ON telemetry_logs (session_id, created_at DESC);
