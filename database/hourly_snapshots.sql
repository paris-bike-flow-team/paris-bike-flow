-- Read-only, bounded aggregation of the consolidated snapshots schema.
-- psycopg named parameters: station_id, start_ts (inclusive), end_ts (exclusive).
-- The unique (station_id, src_ts) index prevents duplicate samples.
-- Source provenance is not stored: no historical/live preference can be inferred.
SELECT
    -- Label each bucket with the Unix timestamp at the start of its UTC hour.
    to_timestamp(floor(src_ts / 3600.0) * 3600) AS hour_start,
    -- AVG, MIN and MAX each use the non-null readings in their own column.
    AVG(bikes) AS avg_bikes,
    MIN(bikes) AS min_bikes,
    MAX(bikes) AS max_bikes,
    AVG(docks) AS avg_docks,
    AVG(mechanical) AS avg_mechanical,
    AVG(ebike) AS avg_ebike,
    -- Count every snapshot for coverage, and valid bike/dock samples separately.
    COUNT(*) AS observation_count,
    COUNT(bikes) AS bike_sample_count,
    COUNT(docks) AS dock_sample_count
FROM public.snapshots
-- Limit the indexed station/timestamp range before aggregating. Adjacent date
-- ranges meet at midnight without counting the boundary reading twice.
WHERE station_id = %(station_id)s
  AND src_ts >= %(start_ts)s
  AND src_ts < %(end_ts)s
-- Emit one row per observed epoch hour, ordered from earliest to latest.
GROUP BY floor(src_ts / 3600.0)
ORDER BY hour_start;
