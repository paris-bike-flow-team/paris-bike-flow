"""Retrieve the latest station availability from PostgreSQL.

The live dashboard uses a common snapshot timestamp to present station
availability from the same collection cycle.

The query is designed to benefit from the composite index on
(station_id, src_ts), avoiding an unrestricted scan of historical
observations when suitable index scans are selected by PostgreSQL.

Related architecture decisions:
    ADR-007: Indexed PostgreSQL table.
    ADR-008: Unified PostgreSQL storage.
    ADR-010: Streamlit visualization.
"""

import pandas as pd

from dashboard.db import query_frame

# Query strategy:
# 1. Retrieve the latest observation timestamp for each station.
# 2. Determine the maximum timestamp across those station-level results.
# 3. Retrieve observations matching that global timestamp.
# 4. Join station metadata for geographic visualization.
#
# LATERAL allows each station-specific lookup to reference station_id.
# ORDER BY src_ts DESC LIMIT 1 can benefit from the composite index.
#
# Stations without an observation at the global latest timestamp
# are excluded rather than displaying older observations as current.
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
    """Retrieve the latest station availability and metadata.

    Returns:
        pd.DataFrame: Station identifiers, geographic coordinates,
            availability metrics, operational flags and timestamps.

    Collection and source-reported Unix timestamps are converted
    to PostgreSQL timestamps by the query.

    Database connectivity and query execution are delegated to
    the shared database access module.

    Freshness calculations are performed separately by freshness.py.
    """
    return query_frame(LATEST_STATIONS_QUERY)
