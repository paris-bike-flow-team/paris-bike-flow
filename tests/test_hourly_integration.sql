
-- Paris Bike Flow
-- Integration test for hourly aggregation
-- All test changes are rolled back.

BEGIN;

-- 1. Create an isolated test station.
INSERT INTO stations (
    station_id, name, latitude, longitude, capacity
)
VALUES (
    -999998, 'Integration Test Station', 48.8566, 2.3522, 30
);

-- 2. Add historical and live observations.
INSERT INTO station_observations (
    station_id,
    observed_at,
    bikes_available,
    docks_available,
    source
)
VALUES
    (-999998, '2026-01-01 10:00:00+00', 12, 18, 'historical'),
    (-999998, '2026-01-01 10:15:00+00', 16, 14, 'historical'),
    (-999998, '2026-01-01 10:30:00+00', 14, 16, 'historical'),
    (-999998, '2026-01-01 10:45:00+00', 18, 12, 'historical'),
    (-999998, '2026-01-01 10:30:00+00', 25, 5, 'live'),
    (-999998, '2026-01-01 11:00:00+00', 8, 22, 'live'),
    (-999998, '2026-01-01 11:30:00+00', 10, 20, 'live');

-- 3. Execute the actual aggregation script.
\ir ../database/hourly_aggregation.sql

-- 4. Check both hours and source precedence.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM station_hourly_stats
        WHERE station_id = -999998
          AND hour_start = '2026-01-01 10:00:00+00'
          AND avg_bikes_available = 15
          AND min_bikes_available = 12
          AND max_bikes_available = 18
          AND avg_docks_available = 15
          AND observation_count = 4
    ) THEN
        RAISE EXCEPTION 'FAIL: historical hourly aggregation';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM station_hourly_stats
        WHERE station_id = -999998
          AND hour_start = '2026-01-01 11:00:00+00'
          AND avg_bikes_available = 9
          AND min_bikes_available = 8
          AND max_bikes_available = 10
          AND avg_docks_available = 21
          AND observation_count = 2
    ) THEN
        RAISE EXCEPTION 'FAIL: live hourly aggregation';
    END IF;

    RAISE NOTICE 'PASS: historical and live hourly calculations';
END $$;

-- 5. Run the same aggregation a second time.
\ir ../database/hourly_aggregation.sql

-- 6. Verify that rerunning does not create duplicates.
DO $$
BEGIN
    IF (
        SELECT COUNT(*)
        FROM station_hourly_stats
        WHERE station_id = -999998
    ) <> 2 THEN
        RAISE EXCEPTION 'FAIL: duplicate hourly rows';
    END IF;

    RAISE NOTICE 'PASS: repeated aggregation creates no duplicates';
END $$;

-- 7. Discard all test changes.
ROLLBACK;
