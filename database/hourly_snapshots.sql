-- Read-only, bounded aggregation of the consolidated snapshots schema.
-- psycopg named parameters: station_id, start_ts (inclusive), end_ts (exclusive).
-- The unique (station_id, src_ts) index prevents duplicate samples.
-- Source provenance is not stored: no historical/live preference can be inferred.
SELECT
    to_timestamp(floor(src_ts / 3600.0) * 3600) AS hour_start,
    AVG(bikes) AS avg_bikes,
    MIN(bikes) AS min_bikes,
    MAX(bikes) AS max_bikes,
    AVG(docks) AS avg_docks,
    AVG(mechanical) AS avg_mechanical,
    AVG(ebike) AS avg_ebike,
    COUNT(*) AS observation_count,
    COUNT(bikes) AS bike_sample_count,
    COUNT(docks) AS dock_sample_count
FROM public.snapshots
WHERE station_id = %(station_id)s
  AND src_ts >= %(start_ts)s
  AND src_ts < %(end_ts)s
GROUP BY floor(src_ts / 3600.0)
ORDER BY hour_start;
