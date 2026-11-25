-- Paris Bike Flow
-- PostgreSQL database schema
-- Synchronized with Cloud SQL on 2026-11-24
-- Cloud PostgreSQL version: 16.15

-- Shared live and historical station observations.
-- Timestamps are stored as Unix seconds (UTC).

CREATE TABLE IF NOT EXISTS public.snapshots (
    src_ts BIGINT NOT NULL,
    station_id BIGINT NOT NULL,
    bikes SMALLINT,
    docks SMALLINT,
    mechanical SMALLINT,
    ebike SMALLINT,
    last_reported BIGINT,
    is_installed SMALLINT,
    is_renting SMALLINT,
    is_returning SMALLINT
);

-- Index for station and timestamp queries.

CREATE INDEX IF NOT EXISTS idx_snapshots_station_ts
ON public.snapshots (station_id, src_ts);

-- Unique index for duplicate prevention.

CREATE UNIQUE INDEX IF NOT EXISTS uq_snapshots_station_ts
ON public.snapshots (station_id, src_ts);