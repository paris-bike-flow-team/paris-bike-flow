-- Paris Bike Flow
-- BigQuery schema
-- Draft for team review

CREATE TABLE IF NOT EXISTS stations (
    station_id INT64 NOT NULL,
    station_code STRING,
    name STRING NOT NULL,
    latitude FLOAT64 NOT NULL,
    longitude FLOAT64 NOT NULL,
    capacity INT64
);

CREATE TABLE IF NOT EXISTS station_observations (
    station_id INT64 NOT NULL,
    observed_at TIMESTAMP NOT NULL,
    last_reported_at TIMESTAMP,
    bikes_available INT64 NOT NULL,
    docks_available INT64 NOT NULL,
    mechanical_available INT64,
    ebikes_available INT64,
    is_installed BOOL,
    is_renting BOOL,
    is_returning BOOL,
    source STRING NOT NULL
)
PARTITION BY DATE(observed_at)
CLUSTER BY station_id, source;
