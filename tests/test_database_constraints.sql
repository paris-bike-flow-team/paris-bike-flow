
-- Paris Bike Flow
-- Tests for database constraints
-- All test data is rolled back.

BEGIN;

-- Create a valid test station.
INSERT INTO stations (
    station_id, name, latitude, longitude, capacity
)
VALUES (
    -999997, 'Constraint Test Station', 48.8566, 2.3522, 30
);

-- Test 1: CHECK constraint
-- Negative bike counts must be rejected.
DO $$
BEGIN
    BEGIN
        INSERT INTO station_observations (
            station_id, observed_at,
            bikes_available, docks_available, source
        )
        VALUES (
            -999997, '2026-01-01 10:00:00+00',
            -5, 20, 'historical'
        );

        RAISE EXCEPTION 'FAIL: CHECK accepted negative bikes';

    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: CHECK rejects negative bikes';
    END;
END $$;

-- Test 2: FOREIGN KEY constraint
-- Observations must reference an existing station.
DO $$
BEGIN
    BEGIN
        INSERT INTO station_observations (
            station_id, observed_at,
            bikes_available, docks_available, source
        )
        VALUES (
            -999996, '2026-01-01 10:00:00+00',
            10, 20, 'historical'
        );

        RAISE EXCEPTION 'FAIL: FOREIGN KEY accepted unknown station';

    EXCEPTION
        WHEN foreign_key_violation THEN
            RAISE NOTICE 'PASS: FOREIGN KEY rejects unknown station';
    END;
END $$;

-- Test 3: UNIQUE constraint
-- The same observation must not be inserted twice.
INSERT INTO station_observations (
    station_id, observed_at,
    bikes_available, docks_available, source
)
VALUES (
    -999997, '2026-01-01 11:00:00+00',
    10, 20, 'historical'
);

DO $$
BEGIN
    BEGIN
        INSERT INTO station_observations (
            station_id, observed_at,
            bikes_available, docks_available, source
        )
        VALUES (
            -999997, '2026-01-01 11:00:00+00',
            10, 20, 'historical'
        );

        RAISE EXCEPTION 'FAIL: UNIQUE accepted duplicate observation';

    EXCEPTION
        WHEN unique_violation THEN
            RAISE NOTICE 'PASS: UNIQUE rejects duplicate observation';
    END;
END $$;

-- Test 4: NOT NULL constraint
-- Station name must not be NULL.
DO $$
BEGIN
    BEGIN
        INSERT INTO stations (
            station_id, name, latitude, longitude, capacity
        )
        VALUES (
            -999995, NULL, 48.8566, 2.3522, 30
        );

        RAISE EXCEPTION 'FAIL: NOT NULL accepted missing station name';

    EXCEPTION
        WHEN not_null_violation THEN
            RAISE NOTICE 'PASS: NOT NULL rejects missing station name';
    END;
END $$;

-- Discard all test changes.
ROLLBACK;
