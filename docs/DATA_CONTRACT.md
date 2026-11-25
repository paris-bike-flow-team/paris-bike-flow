
# Paris Bike Flow — Shared Data Contract

> Draft for team review and approval on Monday.

## 1. Purpose

Both the live streaming pipeline and the historical batch pipeline
must transform their source data into a common structure before
writing observations to PostgreSQL.

This contract defines the proposed field names, data types,
timestamp rules, and validation requirements.

## 2. Common Observation Fields

| Field | PostgreSQL type | Meaning |
|---|---|---|
| station_id | BIGINT | Unique Vélib' station identifier |
| observed_at | TIMESTAMPTZ | Time the snapshot was collected |
| last_reported_at | TIMESTAMPTZ | Time the station last reported its status |
| bikes_available | INTEGER | Total available bikes |
| docks_available | INTEGER | Available parking docks |
| mechanical_available | INTEGER | Available mechanical bikes |
| ebikes_available | INTEGER | Available electric bikes |
| is_installed | BOOLEAN | Station is installed |
| is_renting | BOOLEAN | Rentals are enabled |
| is_returning | BOOLEAN | Returns are enabled |
| source | TEXT | Origin: live or historical |

TIMESTAMPTZ means a timestamp with time-zone awareness.
We will store and process timestamps in UTC (Coordinated Universal Time).

## 3. Source Field Mapping

| Common field | Live API | Historical Parquet |
|---|---|---|
| station_id | station_id | station_id |
| observed_at | API collection time | src_ts |
| last_reported_at | last_reported | last_reported |
| bikes_available | num_bikes_available | bikes |
| docks_available | num_docks_available | docks |
| mechanical_available | mechanical in num_bikes_available_types | mechanical |
| ebikes_available | ebike in num_bikes_available_types | ebike |
| is_installed | is_installed | is_installed |
| is_renting | is_renting | is_renting |
| is_returning | is_returning | is_returning |
| source | "live" | "historical" |

## 4. Station Metadata

The `stations` table will contain:

| Field | PostgreSQL type |
|---|---|
| station_id | BIGINT PRIMARY KEY |
| station_code | TEXT |
| name | TEXT |
| latitude | DOUBLE PRECISION |
| longitude | DOUBLE PRECISION |
| capacity | INTEGER |

Station metadata comes from the Vélib' station information
endpoint or the historical `stations.csv` file.

## 5. Proposed Validation Rules

- `station_id` must not be null.
- Bike and dock counts must not be negative.
- Mechanical and electric bike counts should be checked
  against total available bikes.
- Timestamps must be converted from Unix seconds to UTC.
- Duplicate observations must not create duplicate records.
- Missing or inconsistent values must be logged.
- Station observations with unexpectedly old timestamps
  should be flagged as stale.

## 6. Timestamp Rules

`observed_at` represents when a snapshot was collected.

`last_reported_at` represents when the station last updated
its status.

These timestamps can differ, and both must be preserved.

Do not automatically reject observations solely because
`last_reported_at` is slightly later than `observed_at`.

## 7. Database Integration

Both pipelines will write normalized records into the
same PostgreSQL database.

Proposed tables:

- `stations` — Station metadata
- `station_observations` — Historical and live observations
- `station_latest_status` — Most recent station availability
- `station_hourly_stats` — Hourly station aggregates
- `ingestion_runs` — Pipeline execution information

These are tables within one database, not separate
Bronze, Silver, and Gold databases.

## 8. Open Decisions for the Team

- Exact uniqueness key for station observations
- Handling of overlapping historical and live records
- Data retention period
- Handling of missing or inconsistent readings
- How frequently hourly aggregates are refreshed

These decisions must be agreed upon before both pipelines
begin writing production data.
