
-- Paris Bike Flow
-- PostgreSQL database schema
-- Draft for team review

-- stations table
CREATE TABLE IF NOT EXISTS stations (
    station_id BIGINT PRIMARY KEY,
    station_code TEXT,
    name TEXT NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    capacity INTEGER CHECK (capacity >= 0)
);


-- station_observations table
-- Silver layer: normalized live and historical observations

CREATE TABLE IF NOT EXISTS station_observations (
    observation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    station_id BIGINT NOT NULL
        REFERENCES stations(station_id),

    observed_at TIMESTAMPTZ NOT NULL,
    last_reported_at TIMESTAMPTZ,

    bikes_available INTEGER NOT NULL
        CHECK (bikes_available >= 0),

    docks_available INTEGER NOT NULL
        CHECK (docks_available >= 0),

    mechanical_available INTEGER
        CHECK (mechanical_available >= 0),

    ebikes_available INTEGER
        CHECK (ebikes_available >= 0),

    is_installed BOOLEAN,
    is_renting BOOLEAN,
    is_returning BOOLEAN,

    source TEXT NOT NULL
        CHECK (source IN ('live', 'historical')),

    CONSTRAINT unique_station_observation
        UNIQUE (station_id, observed_at, source)
);


-- ingestion_runs table
-- Operational monitoring: track pipeline executions

CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    pipeline TEXT NOT NULL
        CHECK (pipeline IN ('live', 'historical')),

    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,

    status TEXT NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'success', 'partial', 'failed')),

    records_read INTEGER NOT NULL DEFAULT 0
        CHECK (records_read >= 0),

    records_written INTEGER NOT NULL DEFAULT 0
        CHECK (records_written >= 0),

    records_invalid INTEGER NOT NULL DEFAULT 0
        CHECK (records_invalid >= 0),

    records_duplicate INTEGER NOT NULL DEFAULT 0
        CHECK (records_duplicate >= 0),

    error_message TEXT,

    CHECK (finished_at IS NULL OR finished_at >= started_at)
);


-- station_latest_status (Gold layer) 
-- Gold layer: latest known availability per station

CREATE TABLE IF NOT EXISTS station_latest_status (
    station_id BIGINT PRIMARY KEY
        REFERENCES stations(station_id),

    observed_at TIMESTAMPTZ NOT NULL,
    last_reported_at TIMESTAMPTZ,

    bikes_available INTEGER NOT NULL
        CHECK (bikes_available >= 0),

    docks_available INTEGER NOT NULL
        CHECK (docks_available >= 0),

    mechanical_available INTEGER
        CHECK (mechanical_available >= 0),

    ebikes_available INTEGER
        CHECK (ebikes_available >= 0),

    is_installed BOOLEAN,
    is_renting BOOLEAN,
    is_returning BOOLEAN,

    source TEXT NOT NULL
        CHECK (source IN ('live', 'historical'))
);


-- station_hourly_stats table
-- Gold layer: hourly station availability statistics

CREATE TABLE IF NOT EXISTS station_hourly_stats (
    station_id BIGINT NOT NULL
        REFERENCES stations(station_id),

    hour_start TIMESTAMPTZ NOT NULL,

    avg_bikes_available DOUBLE PRECISION,
    min_bikes_available INTEGER,
    max_bikes_available INTEGER,

    avg_docks_available DOUBLE PRECISION,

    observation_count INTEGER NOT NULL
        CHECK (observation_count >= 0),

    PRIMARY KEY (station_id, hour_start)
);



-- Data aggregation policy (proposed for team approval)
--
-- Historical observations are used to calculate hourly
-- statistics before the live pipeline's cutover time.
--
-- Live observations are used from the cutover time onward.
--
-- This prevents historical and live observations from
-- being counted twice in hourly averages.
--
-- The cutover time must be recorded explicitly.
-- Any gaps in live collection will be handled separately.
