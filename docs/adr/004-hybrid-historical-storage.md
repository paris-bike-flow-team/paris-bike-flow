
# ADR-004: Initial Hybrid Historical Storage Strategy

## Metadata

- Decision status: Superseded by ADR-008
- Implementation status: Replaced
- Original decision date: 2026-11-22
- Decision owners: Paris Bike Flow team
- Selected option: Option B — Hybrid Storage
- Related ADRs: ADR-003, ADR-005, ADR-006, ADR-007, ADR-008

## Context

Paris Bike Flow integrates a large historical Vélib' dataset
distributed as Parquet files through Hugging Face.

The historical data must support:

- Station-level historical analysis.
- Bike availability trends.
- Hourly availability patterns.
- Long-range historical comparisons.
- Future forecasting capabilities.
- Interactive dashboard queries.

Storing every historical observation in PostgreSQL provides
maximum analytical flexibility but increases storage requirements
and database workload.

Storing only aggregated observations reduces storage requirements
but removes access to detailed historical measurements.

The team therefore evaluated three historical storage strategies.

## Alternatives Considered

### Option A — Store All Observations in PostgreSQL

Load the complete historical dataset into PostgreSQL.

Advantages:

- Full historical detail remains available.
- Flexible analytical queries.
- Simple access through SQL.
- No need to retrieve original files for routine analysis.
- Aggregations can be calculated when required.

Disadvantages:

- Higher database storage requirements.
- Larger indexes.
- Longer initial ingestion time.
- Potentially expensive analytical queries.
- Increasing database maintenance requirements.

### Option B — Hybrid Storage

Retain the original Parquet files as historical source data,
load a selected raw historical time window into PostgreSQL,
and store hourly aggregates for longer-range dashboard charts.

Advantages:

- Balance between storage efficiency and analytical flexibility.
- Detailed observations remain available for selected periods.
- Smaller operational database.
- Efficient long-range historical queries.
- Original historical files remain available for reprocessing.
- Supports hourly forecasting baselines.

Disadvantages:

- Multiple representations of historical data.
- Additional aggregation logic.
- More complex ingestion and retention workflows.
- Potential inconsistencies between raw and aggregated data.
- Older detailed observations require reloading source files.

### Option C — Store Aggregates Only

Process historical Parquet files and store only aggregated
observations in PostgreSQL.

Advantages:

- Minimal database storage requirements.
- Efficient historical dashboard queries.
- Reduced database maintenance overhead.

Disadvantages:

- Loss of detailed observation-level access in PostgreSQL.
- Reduced flexibility for new analytical requirements.
- Limited investigation of individual observations.
- Reprocessing required when aggregation requirements change.

## Original Decision

Select Option B — Hybrid Historical Storage.

The original design consists of three data representations:

| Data representation | Storage | Purpose |
|---|---|---|
| Original historical data | Parquet files | Source preservation and reprocessing |
| Selected raw observations | PostgreSQL | Detailed historical analysis |
| Hourly aggregates | station_hourly_stats | Long-range analytics and forecasting baselines |

The original Parquet files remain the historical source data.

PostgreSQL stores a selected subset of detailed observations
and precomputed hourly summaries.

## Original Architecture

```mermaid
flowchart LR
    A["Historical Parquet Files"] --> B["Batch Processing"]

    B --> C[("Selected Raw Observations")]
    B --> D["Hourly Aggregation"]
    D --> E[("station_hourly_stats")]

    C --> F["Detailed Historical Analysis"]
    E --> G["Long-Range Dashboard Charts"]
    E --> H["Forecasting Baselines"]
```

This diagram represents the original accepted architecture,
not the final implemented storage model.

## Rationale

The hybrid approach was selected to balance:

- Database storage costs.
- Historical query performance.
- Availability of detailed observations.
- Long-term analytical requirements.
- Future forecasting capabilities.

Parquet is a column-oriented file format that supports
efficient compression and analytical data processing.

Retaining the original Parquet files allows historical data
to be reprocessed when analytical requirements change.

Precomputed hourly aggregates reduce the amount of data
that must be queried for longer historical periods.

The selected raw time window provides access to detailed
observations without requiring every historical record
to remain in the operational database.

## Hourly Aggregation Strategy

The proposed station_hourly_stats table was intended
to store hourly summaries for individual stations.

Potential analytical measurements include:

- Average available bikes.
- Minimum available bikes.
- Maximum available bikes.
- Average available docks.
- Mechanical bike availability.
- Electric bike availability.
- Number of observations per hour.

These summaries support:

- Daily availability patterns.
- Historical station comparisons.
- Peak demand analysis.
- Long-range historical visualization.
- Baseline forecasting.

The detailed hourly aggregation decision is documented
separately in ADR-006.

## Positive Consequences

- Reduced operational database storage requirements.
- Faster access to precomputed historical summaries.
- Preservation of original historical source data.
- Support for detailed and aggregated analytics.
- Reduced repeated aggregation workload.
- Foundation for future forecasting capabilities.

## Negative Consequences

- Additional ingestion and transformation complexity.
- Multiple data representations to maintain.
- Need to define raw data retention rules.
- Need to refresh or rebuild hourly aggregates.
- Potential inconsistencies between detailed and aggregated data.
- Reduced immediate access to older detailed observations.
- Additional development and testing effort.

## Architecture Evolution

During implementation, the team simplified the storage
architecture and loaded the historical observations into
the same PostgreSQL database used by the streaming pipeline.

The final MVP uses two core tables:

- public.stations
- public.snapshots

MVP stands for Minimum Viable Product.

Live and historical observations share the snapshots table.

Hourly aggregations are calculated using SQL queries
rather than maintained in a dedicated station_hourly_stats table.

```mermaid
flowchart LR
    A["Historical Parquet Files"] --> B["Historical Batch Loader"]
    C["Live Streaming Pipeline"] --> D[("PostgreSQL snapshots")]
    B --> D

    D --> E["Live Queries"]
    D --> F["Hourly SQL Aggregations"]

    E --> G["Live Dashboard"]
    F --> H["Historical Dashboard"]
```

This simplified architecture reduced the number of database
objects and transformation workflows required for the MVP.

The final storage decision is documented in ADR-008.

## Original Versus Final Architecture

| Aspect | Original hybrid design | Final MVP |
|---|---|---|
| Original historical files | Retained at source | Available at source |
| Raw historical storage | Selected time window | Imported historical dataset |
| Live observations | PostgreSQL | PostgreSQL |
| Hourly summaries | Dedicated aggregate table | Calculated through SQL |
| Historical detail | Limited in PostgreSQL | Available for imported observations |
| Retention management | Required | Not automated |
| Aggregation maintenance | Required | Calculated on demand |
| Implementation complexity | Higher | Lower |

## Current Implementation

Relevant implementation files:

| File | Responsibility |
|---|---|
| ingest.py | Historical Parquet ingestion |
| database/schema.sql | Shared observation schema |
| database/stations_schema.sql | Station metadata schema |
| database/hourly_snapshots.sql | Hourly aggregation SQL |
| dashboard/history_queries.py | Historical database queries |
| dashboard/history.py | Historical visualization |

The reference implementation contains approximately
59 million historical observations.

The original dedicated station_hourly_stats table is
not part of the final two-table MVP architecture.

Historical aggregation remains an implemented capability,
but its storage strategy differs from the original decision.

## Validation

The final architecture can be evaluated by verifying:

- Historical observations exist in public.snapshots.
- Live observations are inserted into the same table.
- Historical queries support station-level filtering.
- Hourly aggregations produce historical summaries.
- The historical dashboard displays the calculated results.
- Original historical source files remain available for reprocessing.

Storage usage and historical query performance should be
measured before introducing additional storage layers.

## Future Considerations

The hybrid storage strategy may become appropriate again if:

- PostgreSQL storage costs increase significantly.
- Historical query performance deteriorates.
- Long-range aggregations become computationally expensive.
- Live and historical workloads compete for database resources.
- Historical observation retention requirements change.
- Forecasting requires regularly refreshed analytical datasets.

Potential future solutions include:

- Precomputed hourly aggregation tables.
- PostgreSQL materialized views.
- Time-based PostgreSQL partitioning.
- Automated raw data retention.
- Parquet archival in object storage.
- BigQuery for dedicated analytical workloads.

These solutions should be evaluated using measured workload,
storage, performance and cost requirements.

They are not implemented capabilities of the current MVP.

## References

- [System Architecture](../ARCHITECTURE.md)
- [ADR-003: Initial Database Design](003-initial-database-design.md)
- [ADR-005: Raw Data Retention](005-raw-data-retention.md)
- [ADR-006: Hourly Aggregations](006-hourly-aggregations.md)
- [ADR-008: Unified PostgreSQL Storage](008-unified-postgresql-storage.md)

---

Original decision date: 2026-11-22

Reference implementation: Git commit 37dbe3e

Documentation note: Option B and the station_hourly_stats
strategy reflect the original accepted decision. Detailed
trade-offs and diagrams are retrospective explanations.
