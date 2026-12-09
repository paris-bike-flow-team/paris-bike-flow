# Paris Bike Flow — Shared Data Contract

**Version:** 2.1

**Updated:** 24 November 2026

**Status:** Verified operational integration; cloud deployment and analytics integration pending
## 1. Purpose

This document defines the shared technical contract for Paris Bike Flow.

The objectives are to:

- Ensure compatibility between live streaming, historical ingestion and dashboard components.
- Prevent duplicate observations.
- Preserve consistent timestamps.
- Support independent development by all four team members.
- Enable live station monitoring and historical analytics.
- Provide secure and reliable cloud deployment.

## 2. System Architecture

### 2.1 Live streaming pipeline

Vélib' API → Python Producer → RabbitMQ → Python Consumer → Cloud SQL PostgreSQL → Streamlit

### 2.2 Historical batch pipeline

Historical Parquet files → Historical Loader → Cloud SQL PostgreSQL

### 2.3 Analytics pipeline

Cloud SQL PostgreSQL → Analytics Transfer → BigQuery → Historical Aggregations and Forecasting → Streamlit

The Cloud SQL-to-BigQuery transfer mechanism remains subject to team agreement.

### 2.4 Database responsibilities

| Database | Responsibility |
|---|---|
| Cloud SQL PostgreSQL | Operational data, station metadata, live and historical observations |
| BigQuery | Historical analytics, hourly aggregations and analytical queries |

### 2.5 Supported environments

- Local development using PostgreSQL and RabbitMQ in Docker.
- Local application services connected to Cloud SQL through Cloud SQL Auth Proxy.
- Planned cloud deployment using Docker Compose on a Google Cloud VM (Virtual Machine).

## 3. Live Message Contract

The producer retrieves station availability from the Vélib' API approximately every 60 seconds.

Each RabbitMQ message contains one snapshot of station availability.

```json
{
  "observed_at": "2026-11-24T20:00:00+00:00",
  "stations": [
    {
      "station_id": 12345,
      "num_bikes_available": 15,
      "num_docks_available": 10,
      "num_bikes_available_types": [
        {"mechanical": 9},
        {"ebike": 6}
      ],
      "last_reported": 1795550400,
      "is_installed": 1,
      "is_renting": 1,
      "is_returning": 1
    }
  ]
}
```

| Field | Type | Description |
|---|---|---|
| observed_at | ISO 8601 string | Collection timestamp in UTC |
| stations | Array | Station availability records |

The `source` field is no longer part of the message or database contract.

### RabbitMQ configuration

- Queue: `velib_snapshots`
- Serialization: JSON (JavaScript Object Notation)
- Encoding: UTF-8
- Durable queue: enabled
- Persistent messages: enabled
- Default polling interval: 60 seconds

## 4. Shared PostgreSQL Database

Database name: `velib`

The deployed Cloud SQL schema has been inspected and verified.

### 4.1 Snapshots table

Table: `public.snapshots`

| Column | PostgreSQL type | Nullable |
|---|---|---|
| src_ts | BIGINT | No |
| station_id | BIGINT | No |
| bikes | SMALLINT | Yes |
| docks | SMALLINT | Yes |
| mechanical | SMALLINT | Yes |
| ebike | SMALLINT | Yes |
| last_reported | BIGINT | Yes |
| is_installed | SMALLINT | Yes |
| is_renting | SMALLINT | Yes |
| is_returning | SMALLINT | Yes |

Both live and historical observations are stored in this table.

Station identifiers require BIGINT because some identifiers exceed the standard INTEGER range.

### 4.2 Existing indexes

```sql
CREATE INDEX idx_snapshots_station_ts
ON public.snapshots (station_id, src_ts);

CREATE UNIQUE INDEX uq_snapshots_station_ts
ON public.snapshots (station_id, src_ts);
```

The unique index prevents duplicate observations and supports the consumer's conflict-handling logic.

Both indexes currently exist in Cloud SQL. Potential index redundancy should be reviewed separately before making any changes.

### 4.3 Station metadata table

Table: `public.stations`

| Column | PostgreSQL type | Constraints |
|---|---|---|
| station_id | BIGINT | Primary key |
| station_code | TEXT | Nullable |
| name | TEXT | NOT NULL |
| latitude | DOUBLE PRECISION | NOT NULL, between -90 and 90 |
| longitude | DOUBLE PRECISION | NOT NULL, between -180 and 180 |
| capacity | INTEGER | Non-negative when present |
| observed_capacity | INTEGER | Non-negative when present |

The station metadata table has been created and populated in Cloud SQL.

Validation results:

- Total stations: 1,526
- Unique station identifiers: 1,526
- Missing coordinates: 0
- Stations with zero official capacity: 6

Official and observed capacities are preserved separately.

No foreign key currently connects snapshots to stations in the deployed Cloud SQL schema. This allows historical observations to be retained even when station metadata is unavailable.

### 4.4 Schema and loader files

- `database/schema.sql`
- `database/stations_schema.sql`
- `database/load_stations.py`

The station loader uses an UPSERT operation to insert or update station metadata without creating duplicates.

Current CSV location:

`tests/data_exploration/data/stations.csv`

Relocation to a dedicated reference data directory is tracked in a GitHub Issue and requires coordination with M3.

## 5. Field Mapping

| Database column | Live API / message | Historical Parquet |
|---|---|---|
| src_ts | observed_at converted to Unix seconds | src_ts |
| station_id | station_id | station_id |
| bikes | num_bikes_available | bikes |
| docks | num_docks_available | docks |
| mechanical | mechanical in num_bikes_available_types | mechanical |
| ebike | ebike in num_bikes_available_types | ebike |
| last_reported | last_reported | last_reported |
| is_installed | is_installed | is_installed |
| is_renting | is_renting | is_renting |
| is_returning | is_returning | is_returning |

The historical loader must preserve original historical timestamps and follow the shared schema.

## 6. Timestamp Rules

All timestamps must represent UTC (Coordinated Universal Time).

### observed_at

ISO 8601 collection timestamp generated by the live producer.

### src_ts

Snapshot timestamp stored as Unix seconds.

```python
src_ts = int(observed_at.timestamp())
```

### last_reported

Source-reported station timestamp supplied by the Vélib' API or historical dataset.

### Important distinction

- `src_ts` represents the snapshot collection time for live observations.
- `last_reported` represents the source-reported station timestamp.

A recently collected snapshot does not guarantee that every station has recently reported its availability.

Both timestamps must be preserved.

## 7. Validation Rules

### Currently implemented

- Incoming messages must contain valid JSON.
- Collection timestamps must include timezone information.
- Required identifiers and availability counts must be convertible to integers.
- Missing optional bike-type information is represented by NULL.
- Invalid messages are rejected.
- Duplicate observations are prevented by the unique index.

### Additional requirements

- Validate non-negative availability counts.
- Validate station status flags.
- Check consistency between total bikes and bike-type counts.
- Preserve missing values rather than automatically replacing them with zero.
- Log unexpected observations.
- Apply compatible validation rules across historical and live ingestion.

Additional validation requires coordination between M2 and M3.

## 8. Duplicate Prevention

The observation uniqueness key is:

```sql
(station_id, src_ts)
```

The live consumer uses:

```sql
ON CONFLICT (station_id, src_ts)
DO NOTHING
```

This makes repeated insertion