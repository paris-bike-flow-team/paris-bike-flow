
-- Paris Bike Flow
-- Hourly aggregation of bike availability
-- Historical data is preferred when both sources
-- have observations in the same station-hour.

WITH hourly_source AS (
    SELECT
        station_id,
        date_trunc('hour', observed_at) AS hour_start,
        CASE
            WHEN COUNT(*) FILTER (
                WHERE source = 'historical'
            ) > 0
            THEN 'historical'
            ELSE 'live'
        END AS preferred_source
    FROM station_observations
    GROUP BY station_id, date_trunc('hour', observed_at)
),

hourly_aggregates AS (
    SELECT
        o.station_id,
        date_trunc('hour', o.observed_at) AS hour_start,
        AVG(o.bikes_available) AS avg_bikes_available,
        MIN(o.bikes_available) AS min_bikes_available,
        MAX(o.bikes_available) AS max_bikes_available,
        AVG(o.docks_available) AS avg_docks_available,
        COUNT(*)::INTEGER AS observation_count
    FROM station_observations o
    JOIN hourly_source s
      ON o.station_id = s.station_id
     AND date_trunc('hour', o.observed_at) = s.hour_start
     AND o.source = s.preferred_source
    GROUP BY o.station_id, date_trunc('hour', o.observed_at)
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
    station_id,
    hour_start,
    avg_bikes_available,
    min_bikes_available,
    max_bikes_available,
    avg_docks_available,
    observation_count
FROM hourly_aggregates

ON CONFLICT (station_id, hour_start)
DO UPDATE SET
    avg_bikes_available = EXCLUDED.avg_bikes_available,
    min_bikes_available = EXCLUDED.min_bikes_available,
    max_bikes_available = EXCLUDED.max_bikes_available,
    avg_docks_available = EXCLUDED.avg_docks_available,
    observation_count = EXCLUDED.observation_count;
