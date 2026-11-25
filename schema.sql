-- schema.sql
CREATE TABLE IF NOT EXISTS snapshots (
    src_ts        BIGINT    NOT NULL,
    station_id    BIGINT    NOT NULL,
    bikes         SMALLINT,
    docks         SMALLINT,
    mechanical    SMALLINT,
    ebike         SMALLINT,
    last_reported BIGINT,
    is_installed  SMALLINT,
    is_renting    SMALLINT,
    is_returning  SMALLINT
);

CREATE INDEX IF NOT EXISTS idx_snapshots_station_ts
    ON snapshots (station_id, src_ts);
