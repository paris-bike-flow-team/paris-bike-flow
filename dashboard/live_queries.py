import pandas as pd
from dashboard.db import query_frame

LATEST_STATIONS_QUERY = """
WITH latest_snapshot AS (
    SELECT MAX(latest.src_ts) AS src_ts
    FROM public.stations AS s
    CROSS JOIN LATERAL (
        SELECT o.src_ts
        FROM public.snapshots AS o
        WHERE o.station_id = s.station_id
        ORDER BY o.src_ts DESC
        LIMIT 1
    ) AS latest
)
SELECT
    o.station_id,
    s.name AS station_name,
    s.latitude,
    s.longitude,
    s.capacity,
    o.bikes AS bikes_available,
    o.mechanical AS mechanical_bikes,
    o.ebike AS electric_bikes,
    o.docks AS docks_available,
    TO_TIMESTAMP(o.src_ts) AS snapshot_at,
    TO_TIMESTAMP(o.last_reported) AS last_reported_at,
    o.is_installed,
    o.is_renting,
    o.is_returning
FROM public.stations AS s
CROSS JOIN latest_snapshot AS ls
JOIN public.snapshots AS o
    ON o.station_id = s.station_id
    AND o.src_ts = ls.src_ts
ORDER BY s.name;
"""


def get_latest_stations() -> pd.DataFrame:
    """Retrieve the latest station availability and metadata."""
    return query_frame(LATEST_STATIONS_QUERY)
