
# ADR-003: Initial Four-Table Database Design

## Metadata

- Decision status: Superseded by ADR-008
- Implementation status: Replaced
- Original decision date: 2026-11-22
- Decision owners: Paris Bike Flow team
- Related ADRs: ADR-001, ADR-002, ADR-004, ADR-006, ADR-007, ADR-008

## Context

Paris Bike Flow requires a database architecture capable of supporting:

- Station metadata management.
- Continuous live data ingestion.
- Historical data ingestion.
- Fast retrieval of current station availability.
- Historical time-series analytics.
- Duplicate observation prevention.
- Out-of-order observation handling.
- Pipeline execution monitoring.
- Future scalability.

During the initial planning phase, the team selected a PostgreSQL
database design consisting of four core tables.

The objective was to separate database responsibilities while
maintaining a consistent observation model across ingestion pipelines.

## Original Decision

Use four PostgreSQL tables:

| Table | Responsibility |
|---|---|
| stations | Station identity and metadata |
| station_observations | Unified live and historical observations |
| station_latest_status | Latest known status for each station |
| ingestion_runs | Pipeline execution history and operational metrics |

Each table has a distinct responsibility.

The design separates relatively stable station metadata,
time-series observations, current operational state
and ingestion execution information.

## Original Logical Architecture

```mermaid
flowchart LR
    API["Live API"] --> SP["Streaming Pipeline"]
    HF["Historical Parquet"] --> BP["Batch Pipeline"]

    SP --> OBS[("station_observations")]
    BP --> OBS

    SP --> LATEST[("station_latest_status")]

    SP --> RUNS[("ingestion_runs")]
    BP --> RUNS

    META[("stations")] --> LIVE["Live Dashboard"]
    LATEST --> LIVE

    META --> HIST["Historical Dashboard"]
    OBS --> HIST

    RUNS --> MON["Operational Monitoring"]
```

This diagram represents the original proposed design,
not the final implemented database architecture.

## Table Responsibilities

### 1. stations

Purpose:

Maintain station identity and descriptive metadata.

Conceptual attributes include:

- Station identifier.
- Station name.
- Station code.
- Geographic coordinates.
- Station capacity.

Station metadata changes less frequently than station availability.

Separating metadata from observations avoids repeatedly storing
station names and geographic coordinates in every time-series record.

Expected usage:

- Station search.
- Map visualization.
- Station identification.
- Capacity information.
- Joining station metadata with observations.

### 2. station_observations

Purpose:

Store live and historical station observations using a common
time-series data model.

Conceptual attributes include:

- Data source.
- Station identifier.
- Snapshot timestamp.
- Available bikes.
- Available docks.
- Mechanical bike availability.
- Electric bike availability.
- Source-reported timestamp.
- Operational station status.

The table was intended to support:

- Historical trend analysis.
- Time-series queries.
- Hourly aggregations.
- Historical comparisons.
- Future forecasting.
- Duplicate prevention.

The original proposed uniqueness rule was:

```sql
UNIQUE (source, station_id, snapshot_at)
```

Including the source identifier allows observations from
different sources to be distinguished.

This was part of the original proposed design.

The final implementation uses a different observation key.

### 3. station_latest_status

Purpose:

Maintain one current status record per station.

Instead of searching a potentially large historical observation
table every time the live dashboard loads, the application
could retrieve the current station state from a smaller table.

Conceptual attributes include:

- Station identifier.
- Latest observation timestamp.
- Available bikes.
- Available docks.
- Mechanical bike availability.
- Electric bike availability.
- Operational status.

The station identifier would uniquely identify each record.

New observations would update the existing station status
only when the incoming observation is newer.

### Out-of-Order Observation Protection

Streaming and historical observations may arrive out of order.

For example:

| Observation | Timestamp | Arrival order |
|---|---|---|
| A | 12:00 | First |
| B | 12:02 | Second |
| C | 12:01 | Third |

Observation C arrives after observation B but represents
an older station state.

It must not replace the newer status.

The proposed update rule was:

```text
Update latest status only when:

incoming observation timestamp > stored observation timestamp
```

An illustrative PostgreSQL implementation would be:

```sql
INSERT INTO station_latest_status (
    station_id,
    snapshot_at,
    bikes
)
VALUES (
    12345,
    '2026-11-22 12:02:00+00',
    8
)
ON CONFLICT (station_id)
DO UPDATE SET
    snapshot_at = EXCLUDED.snapshot_at,
    bikes = EXCLUDED.bikes
WHERE EXCLUDED.snapshot_at >
      station_latest_status.snapshot_at;
```

This SQL is a conceptual example of the original design.

It is not part of the final implemented schema.

### 4. ingestion_runs

Purpose:

Maintain operational information about pipeline executions.

Conceptual attributes include:

- Execution identifier.
- Pipeline name.
- Data source.
- Execution start time.
- Execution completion time.
- Execution status.
- Records processed.
- Records inserted.
- Duplicate records.
- Error information.

The table was intended to support:

- Ingestion auditing.
- Pipeline monitoring.
- Failure investigation.
- Data lineage at execution level.
- Performance measurements.
- Historical ingestion tracking.

For example:

| Pipeline | Status | Processed | Inserted |
|---|---|---:|---:|
| Live streaming | Success | 1526 | 1526 |
| Live streaming | Success | 1526 | 0 |
| Historical batch | Failed | Unknown | Unknown |

These values are illustrative examples rather than stored
execution records from the implemented system.

## Original Logical Data Model

```mermaid
erDiagram
    STATIONS ||--o{ STATION_OBSERVATIONS : has
    STATIONS ||--o| STATION_LATEST_STATUS : has

    STATIONS {
        bigint station_id PK
        string name
        float latitude
        float longitude
        int capacity
    }

    STATION_OBSERVATIONS {
        string source
        bigint station_id
        timestamp snapshot_at
        int bikes
        int docks
    }

    STATION_LATEST_STATUS {
        bigint station_id PK
        timestamp snapshot_at
        int bikes
        int docks
    }

    INGESTION_RUNS {
        bigint run_id PK
        string pipeline
        timestamp started_at
        timestamp completed_at
        string status
        bigint records_processed
        bigint records_inserted
    }
```

This Entity Relationship Diagram (ERD) is a retrospective
conceptual reconstruction of the original four-table design.

It does not represent an implemented database migration.

## Alternatives Considered

The following comparison retrospectively explains the
architectural alternatives and their trade-offs.

### Alternative 1: Single Observation Table

Store station metadata and observations together.

Advantages:

- Simple initial database structure.
- Fewer tables and joins.
- Straightforward initial ingestion.

Disadvantages:

- Repeated station metadata.
- Increased storage requirements.
- More complicated metadata updates.
- Limited separation of operational responsibilities.

### Alternative 2: Two-Table Design

Maintain separate tables for station metadata and observations.

Advantages:

- Reduced metadata duplication.
- Simple database structure.
- Shared live and historical observations.
- Lower implementation and maintenance effort.

Disadvantages:

- Latest status must be derived from observations.
- No dedicated ingestion audit table.
- Live query performance depends on indexing and query design.

This approach was subsequently selected for the final MVP.

### Alternative 3: Four-Table Design

Maintain separate tables for metadata, observations,
latest status and ingestion execution history.

Advantages:

- Clear separation of responsibilities.
- Efficient current-status retrieval.
- Historical analytics support.
- Explicit operational auditing.
- Protection against outdated status updates.

Disadvantages:

- More database objects to maintain.
- Additional write operations.
- Greater transactional complexity.
- Additional synchronization requirements.
- Increased implementation and testing effort.

This was the original accepted design.

## Original Rationale

The four-table architecture was selected because it addressed
both functional and non-functional project requirements.

The observations table supported historical analytics.

The latest-status table supported efficient live dashboard queries.

The stations table maintained reusable station metadata.

The ingestion-runs table provided a foundation for operational
monitoring and ingestion auditing.

The architecture also incorporated idempotency and timestamp-aware
updates to support reliable data processing.

## Positive Consequences

- Clear separation of database responsibilities.
- Efficient access to current station status.
- Reduced station metadata duplication.
- Unified historical and live observation model.
- Source-level observation identification.
- Explicit ingestion execution tracking.
- Protection against out-of-order status updates.
- Foundation for future operational monitoring.

## Negative Consequences

- Increased implementation complexity.
- Additional database write operations.
- Potential inconsistency between observations and latest status.
- More database constraints and indexes to maintain.
- Additional transactional coordination.
- More extensive integration testing.
- Greater development effort within the limited project timeline.

Maintaining both observation history and a latest-status table
requires careful synchronization.

If one table is updated successfully and another fails,
the dashboard may display inconsistent information.

Transactional coordination would therefore be required.

## Architecture Evolution

During implementation, the database architecture was simplified
to support the project delivery timeline and reduce integration
complexity.

The final MVP uses two core tables:

- public.stations
- public.snapshots

The transition is documented in ADR-008.

```mermaid
flowchart LR
    subgraph Original["Original Four-Table Design"]
        A["stations"]
        B["station_observations"]
        C["station_latest_status"]
        D["ingestion_runs"]
    end

    subgraph Final["Final Two-Table Design"]
        E["stations"]
        F["snapshots"]
        G["Latest-status SQL queries"]
        H["Application and container logs"]
    end

    A --> E
    B --> F
    C -. "Responsibility replaced" .-> G
    D -. "Partial operational alternative" .-> H
```

The diagram shows how responsibilities changed.

It does not imply that all original tables were created
and subsequently migrated.

## Original Versus Final Design

| Responsibility | Original design | Final MVP |
|---|---|---|
| Station metadata | stations | stations |
| Observation storage | station_observations | snapshots |
| Latest station status | Dedicated table | SQL queries |
| Ingestion execution tracking | ingestion_runs | Application logs |
| Observation uniqueness | source, station_id, snapshot_at | station_id, src_ts |
| Source identification | Explicit source attribute | No dedicated source attribute |
| Latest-state synchronization | Timestamp-aware updates | Latest observations derived through queries |
| Historical analytics | Observation queries | Snapshot queries and hourly aggregations |

Application logs provide some operational information,
but they are not a complete replacement for a structured
ingestion audit table.

Removing the source attribute also reduces the ability
to distinguish overlapping observations from different sources.

## Current Implementation Status

The final database schema is defined in:

- database/schema.sql
- database/stations_schema.sql

Relevant implementation files include:

- streaming/consumer.py
- ingest.py
- dashboard/live_queries.py
- dashboard/history_queries.py
- database/hourly_snapshots.sql

The final schema enforces observation uniqueness using:

```sql
UNIQUE (station_id, src_ts)
```

The current live dashboard retrieves recent station observations
through indexed SQL queries rather than maintaining a dedicated
latest-status table.

The original four-table architecture is superseded.

Its individual concepts remain relevant for future development.

## Validation

The final implementation can be inspected using:

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;
```

The expected core application tables are:

- stations
- snapshots

Existing database environments may contain additional
administrative or temporary objects.

The original design should be evaluated as a historical
architectural decision rather than as a currently deployed schema.

## Future Considerations

### Dedicated Latest-Status Table

Reconsider a dedicated latest-status table if:

- Live dashboard queries become too expensive.
- Observation volume grows substantially.
- Dashboard traffic increases.
- Indexed queries no longer meet latency requirements.

A dedicated latest-status table would introduce a
denormalized representation of current station state.

Its performance benefits must be evaluated against the
additional write and consistency requirements.

### Structured Ingestion Audit Table

Reconsider ingestion_runs if the project requires:

- Persistent ingestion execution history.
- Automated operational reporting.
- Historical backfill tracking.
- Failure investigation across multiple executions.
- Structured ingestion metrics.
- Improved data lineage.

### Source Provenance

Reconsider explicit source identification if:

- Additional data sources are integrated.
- Live and historical observations overlap.
- Conflicting observations require reconciliation.
- Source-level auditing becomes necessary.

### Architectural Principle

The original four-table design should not be reintroduced
solely because it was part of the initial plan.

Additional database structures should address measured
performance problems, operational requirements or
data governance needs.

## References

- [System Architecture](../ARCHITECTURE.md)
- [ADR-001: Separate Streaming and Batch](001-separate-streaming-and-batch.md)
- [ADR-002: RabbitMQ Delivery Semantics](002-rabbitmq-delivery-semantics.md)
- [ADR-004: Hybrid Historical Storage](004-hybrid-historical-storage.md)
- [ADR-007: Indexed PostgreSQL Table](007-indexed-postgresql-table.md)
- [ADR-008: Unified PostgreSQL Storage](008-unified-postgresql-storage.md)

---

Original decision date: 2026-11-22

Reference implementation: Git commit 37dbe3e

Documentation note: The original table names, responsibilities
and uniqueness strategy are based on the original architectural
decision. Detailed conceptual attributes, diagrams, SQL examples
and alternative comparisons are retrospective explanations.
