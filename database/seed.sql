-- NALA Sample Seed Data for Local PostgreSQL Testing

WITH inserted_session AS (
    INSERT INTO patrol_sessions (
        drone_callsign, operator_name, feed_mode, model_name, altitude_meters, latitude, longitude, status
    )
    VALUES ('DRONE PATROL 04', 'OP: MIRZA', 'live', 'pending-model', 120, -6.2140, 106.8451, 'active')
    RETURNING id
),
inserted_wind AS (
    INSERT INTO wind_readings (session_id, direction_label, heading_degrees, speed_kmh, spread_risk)
    SELECT id, 'NE', 45, 18.0, 'HIGH' FROM inserted_session
),
inserted_detections AS (
    INSERT INTO detections (session_id, track_id, class_type, confidence, bbox_x, bbox_y, bbox_width, bbox_height, risk_level)
    SELECT id, '01', 'fire', 0.92, 0.56, 0.55, 0.25, 0.31, 'EXTREME' FROM inserted_session
    UNION ALL
    SELECT id, '02', 'smoke', 0.81, 0.16, 0.09, 0.41, 0.44, 'HIGH' FROM inserted_session
)
INSERT INTO telemetry_logs (session_id, severity, confidence, sector, message)
SELECT id, 'fire', 0.92, 'B4', 'FIRE #01 [92%] HOTSPOT LOCK' FROM inserted_session
UNION ALL
SELECT id, 'smoke', 0.81, 'B4', 'SMOKE #02 [81%] PLUME DRIFT NE' FROM inserted_session
UNION ALL
SELECT id, 'info', NULL, 'B4', 'ALT 120m // PATROL-04 ON TRACK' FROM inserted_session;
