CREATE TABLE IF NOT EXISTS public.stations (
    station_id BIGINT PRIMARY KEY,
    station_code TEXT,
    name TEXT NOT NULL,
    latitude DOUBLE PRECISION NOT NULL
        CHECK (latitude BETWEEN -90 AND 90),
    longitude DOUBLE PRECISION NOT NULL
        CHECK (longitude BETWEEN -180 AND 180),
    capacity INTEGER CHECK (capacity >= 0),
    observed_capacity INTEGER CHECK (observed_capacity >= 0)
);