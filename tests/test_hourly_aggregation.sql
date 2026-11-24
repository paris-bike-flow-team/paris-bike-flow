
-- Paris Bike Flow
-- Tests for hourly aggregation
-- Run inside a transaction and roll back all test data.

BEGIN;

-- Create a test station.
INSERT INTO stations (
    station_id, name, latitude, longitude, capacity
)
VALUES (
    -999999, 'Aggregation Test Station', 48.8566, 2.3522, 30
);

-- Four historical observations for the same hour.
INSERT INTO station_observations (
    station_id, observed_at, bikes_available,
    docks_available, source
)
VALUES
    (-999999, '2026-01-01 10:00:00+00', 12, 18, 'historical'),
    (-999999, '2026-01-01 10:15:00+00', 16, 14, 'historical'),
    (-999999, '2026-01-01 10:30:00+00', 14, 16, 'historical'),
    (-999999, '2026-01-01 10:45:00+00', 18, 12, 'historical');

-- Live observation in the same hour.
-- Historical data should take priority.
INSERT INTO station_observations (
    station_id, observed_at, bikes_available,
    docks_available, source
)
VALUES (
    -999999, '2026-01-01 10:30:00+00', 25, 5, 'live'
);

-- Simulate the aggregation for the test station.
WITH preferred_source AS (
    SELECT
        station_id,
        date_trunc('hour', observed_at) AS hour_start,
        CASE
            WHEN COUNT(*) FILTER (
                WHERE source = 'historical'
            ) > 0
            THEN 'historical'
            ELSE 'live'
        END AS source
    FROM station_observations
    WHERE station_id = -999999
    GROUP BY station_id, date_trunc('hour', observed_at)
)
INSERT INTO station_hourly_stats (
    station_id,
    hour_start,
    avg_bikes_available,
    min_bikes_available,
    max_bikes_available,
    avg_docks_available,
    observation_count
)
SELECT
    o.station_id,
    date_trunc('hour', o.observed_at),
    AVG(o.bikes_available),
    MIN(o.bikes_available),
    MAX(o.bikes_available),
    AVG(o.docks_available),
    COUNT(*)::INTEGER
FROM station_observations o
JOIN preferred_source p
    ON o.station_id = p.station_id
    AND date_trunc('hour', o.observed_at) = p.hour_start
    AND o.source = p.source
WHERE o.station_id = -999999
GROUP BY o.station_id, date_trunc('hour', o.observed_at)
ON CONFLICT (station_id, hour_start)
DO UPDATE SET
    avg_bikes_available = EXCLUDED.avg_bikes_available,
    min_bikes_available = EXCLUDED.min_bikes_available,
    max_bikes_available = EXCLUDED.max_bikes_available,
    avg_docks_available = EXCLUDED.avg_docks_available,
    observation_count = EXCLUDED.observation_count;

-- Check calculated results.
DO $$
DECLARE
    result RECORD;
BEGIN
    SELECT *
    INTO STRICT result
    FROM station_hourly_stats
    WHERE station_id = -999999
      AND hour_start = '2026-01-01 10:00:00+00';

    IF result.avg_bikes_available <> 15
       OR result.min_bikes_available <> 12
       OR result.max_bikes_available <> 18
       OR result.avg_docks_available <> 15
       OR result.observation_count <> 4
    THEN
        RAISE EXCEPTION 'Hourly aggregation test failed';
    END IF;

    RAISE NOTICE 'PASS: hourly aggregation values are correct';
    RAISE NOTICE 'PASS: historical source takes priority';
END $$;

-- Remove all test changes.
ROLLBACK;
