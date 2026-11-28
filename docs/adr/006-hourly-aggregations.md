
# ADR-006: Hourly Historical Aggregations

## Metadata

- Decision status: Accepted
- Implementation status: Implemented through on-demand SQL
- Decision period: November 2026
- Decision owners: Paris Bike Flow team
- Related ADRs: ADR-004, ADR-005, ADR-007, ADR-008

## Context

Paris Bike Flow collects station availability observations
approximately every 60 seconds.

Displaying every individual observation over extended
historical periods would introduce:

- Large query result sets.
- Increased data transfer.
- Higher visualization workload.
- Difficult-to-read historical charts.
- Unnecessary detail for long-range trend analysis.

The historical dashboard requires a suitable aggregation
granularity that balances analytical detail, query performance
and visualization readability.

## Decision

Use hourly aggregation as the primary granularity
for historical dashboard analytics.

The original architecture proposed storing precomputed
hourly summaries in a dedicated station_hourly_stats table.

The final implementation retains hourly granularity
but calculates summaries directly from public.snapshots
using PostgreSQL queries.

## Alternatives Considered

| Granularity | Advantages | Disadvantages |
|---|---|---|
| Raw observations | Maximum detail | Large result sets |
| 5-minute aggregation | Detailed short-term trends | More data points |
| 15-minute aggregation | Useful intrahour patterns | Higher visualization workload |
| Hourly aggregation | Balanced detail and readability | Short fluctuations may be hidden |
| Daily aggregation | Efficient long-range analysis | Intraday patterns are lost |

Hourly aggregation was selected as a suitable
starting point for historical availability analysis.

Other granularities may be introduced if future
analytical requirements justify them.

## Rationale

Hourly aggregation supports:

- Identification of morning and evening availability patterns.
- Historical station availability analysis.
- Comparison of mechanical and electric bike availability.
- Identification of periods with low bike availability.
- Identification of periods with limited available docks.
- Future forecasting baselines.
- More readable historical visualizations.

At a theoretical collection frequency of one observation
per minute, one hourly summary represents approximately
60 observations for an individual station.

Actual observation counts may vary because of collection
interruptions, source availability and historical
sampling frequency.

## Implemented Aggregation Metrics

| Output column | SQL function | Meaning |
|---|---|---|
| hour_start | Timestamp bucketing | Beginning of the hourly interval |
| avg_bikes | AVG(bikes) | Mean available bikes |
| min_bikes | MIN(bikes) | Lowest observed bike availability |
| max_bikes | MAX(bikes) | Highest observed bike availability |
| avg_docks | AVG(docks) | Mean available docks |
| avg_mechanical | AVG(mechanical) | Mean available mechanical bikes |
| avg_ebike | AVG(ebike) | Mean available electric bikes |
| observation_count | COUNT(*) | Total observations |
| bike_sample_count | COUNT(bikes) | Non-null bike observations |
| dock_sample_count | COUNT(docks) | Non-null dock observations |

The averages represent arithmetic means of available
samples rather than time-weighted averages.

Availability measurements do not directly represent
the number of rentals or completed journeys.

## Example Aggregation

Consider the following illustrative observations:

| Timestamp | Available bikes |
|---|---:|
| 08:00 | 12 |
| 08:15 | 8 |
| 08:30 | 4 |
| 08:45 | 0 |

The corresponding hourly summary is:

| Metric | Value |
|---|---:|
| Hour | 08:00 |
| Average bikes | 6 |
| Minimum bikes | 0 |
| Maximum bikes | 12 |
| Observation count | 4 |

The example demonstrates aggregation behavior.

It does not represent actual station observations.

## Implementation Architecture

```mermaid
flowchart LR
    A[("PostgreSQL snapshots")] --> B["Station and Date Filters"]
    B --> C["Hourly Time Bucketing"]
    C --> D["SQL Aggregation"]
    D --> E["Streamlit Data Cache"]
    E --> F["Hourly Time Grid"]
    F --> G["Historical Charts"]
```

Aggregation is performed inside PostgreSQL.

The application retrieves aggregated results rather
than transferring all raw observations into Python.

This reduces the amount of data transferred between
the database and dashboard.

## SQL Implementation

The aggregation query is defined in:

database/hourly_snapshots.sql

The reference implementation uses:

```sql
SELECT
    to_timestamp(
        floor(src_ts / 3600.0) * 3600
    ) AS hour_start,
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
```

The query uses parameterized station and timestamp filters.

Aggregation is restricted to the selected station
and requested historical period.

## Timestamp Handling

Observation timestamps are stored as Unix epoch seconds.

Hourly buckets are calculated using:

```sql
floor(src_ts / 3600.0) * 3600
```

One hour contains 3,600 seconds.

The calculation assigns each observation to the
beginning of its corresponding UTC hour.

UTC stands for Coordinated Universal Time.

Using UTC provides consistent hourly intervals
independent of daylight saving time changes.

Future local-time visualization requirements must
consider the Europe/Paris timezone explicitly.

## Date Range Handling

The dashboard accepts inclusive calendar dates.

Internally, these dates are converted into a
half-open UTC timestamp interval:

    start_ts <= src_ts < end_ts

For example, selecting 22 November 2026 means:

- Start: 2026-11-22 00:00:00 UTC, inclusive.
- End: 2026-11-23 00:00:00 UTC, exclusive.

This approach avoids overlapping boundaries
between consecutive query periods.

The maximum supported date range is 31 days.

The restriction limits the workload of individual
historical dashboard queries.

## Missing Data Handling

Missing observations must not be interpreted as
zero available bikes.

The implementation creates a complete hourly
time grid for the requested date range.

Hours without observations remain missing.

For example:

| Hour | Average bikes | Interpretation |
|---|---:|---|
| 08:00 | 6 | Observed availability |
| 09:00 | 0 | Observed zero availability |
| 10:00 | NULL | No available observations |
| 11:00 | 9 | Observed availability |

Zero represents a measured value.

NULL represents missing or unavailable information.

The SQL AVG, MIN and MAX functions ignore NULL values.

COUNT(*) counts all observation rows.

COUNT(column) counts only non-null values
for the specified column.

Sample counts help distinguish data availability
from measured station availability.

## Query Performance

The implementation uses the following mechanisms
to control historical query workload:

- Station-specific filtering.
- Bounded timestamp ranges.
- Composite indexing on station_id and src_ts.
- Database-side aggregation.
- Maximum date range of 31 days.
- Cached historical query results.
- Cached station metadata and timestamp bounds.

The dashboard retrieves station timestamp bounds
using two bounded index probes.

This avoids calculating the minimum and maximum
timestamps through a full historical table scan.

Actual query performance depends on observation
volume, index effectiveness, database resources
and concurrent workloads.

## Caching Strategy

Streamlit caches selected historical query results.

| Cached operation | Time to live |
|---|---:|
| Station metadata | 300 seconds |
| Station timestamp bounds | 300 seconds |
| Hourly aggregation results | 60 seconds |

TTL stands for Time to Live.

Caching reduces repeated database queries when
users request the same information.

Cached results may temporarily differ from
the latest database state.

Caching does not replace database indexing
or efficient SQL query design.

## Precomputed Versus On-Demand Aggregation

| Aspect | Precomputed | On-demand |
|---|---|---|
| Calculation time | Before user request | During user request |
| Additional storage | Required | No dedicated aggregate table |
| Query latency | Potentially lower | Depends on query workload |
| Freshness | Depends on refresh process | Database state at query time, subject to caching |
| Maintenance | Additional refresh workflow | Simpler architecture |
| Late observations | Aggregate refresh required | Included in subsequent uncached queries |
| Flexibility | Limited to stored metrics | Metrics can be recalculated |

The original architecture proposed precomputed
hourly summaries.

The final MVP uses on-demand aggregation to
reduce implementation and maintenance complexity.

MVP stands for Minimum Viable Product.

## Positive Consequences

- Smaller historical query result sets.
- Readable historical visualizations.
- Reduced database-to-application data transfer.
- Flexible analytical calculations.
- No dedicated aggregation refresh workflow.
- Consistent hourly time intervals.
- Explicit distinction between missing and zero values.
- Reduced repeated queries through caching.

## Negative Consequences

- Short-term availability fluctuations may be hidden.
- Repeated uncached queries consume database resources.
- Arithmetic averages may be affected by irregular sampling.
- Historical queries share resources with live ingestion.
- Cached results may temporarily be outdated.
- Hourly summaries do not directly measure rental demand.
- Large analytical workloads may require precomputation.

## Implementation

| File | Responsibility |
|---|---|
| database/hourly_snapshots.sql | Hourly SQL aggregation |
| dashboard/history_queries.py | Query parameters, caching and time grid |
| dashboard/history.py | Historical visualization |
| dashboard/db.py | Database query execution |
| tests/test_hourly_snapshots.py | Hourly aggregation tests |
| tests/test_history.py | Historical dashboard logic tests |

No dedicated persistent hourly aggregation table
is required by the reference implementation.

## Validation

Validation should cover:

- Correct hourly timestamp bucketing.
- Correct average, minimum and maximum values.
- Correct observation and sample counts.
- Station-specific filtering.
- Inclusive start and exclusive end boundaries.
- UTC timestamp consistency.
- Missing hourly intervals.
- Distinction between zero and missing values.
- Rejection of invalid or excessive date ranges.
- Historical query performance.

The repository contains historical aggregation
and dashboard tests.

The existence of these tests does not establish
that every validation scenario has passed.

## Future Considerations

Reconsider precomputed aggregation if:

- Historical query latency becomes unacceptable.
- Multiple users repeatedly request identical summaries.
- Longer historical periods are required.
- Database resource consumption increases significantly.
- Historical analytics interfere with live ingestion.

Potential solutions include:

- PostgreSQL materialized views.
- Dedicated hourly aggregation tables.
- Incremental aggregation workflows.
- Time-based database partitioning.
- BigQuery for analytical workloads.
- Configurable aggregation granularities.
- Time-weighted averages.
- Data completeness indicators.
- Local-time historical visualization.

Any additional aggregation strategy should be
justified through measured performance and
analytical requirements.

## References

- [System Architecture](../ARCHITECTURE.md)
- [Historical Dashboard](../HISTORICAL_DASHBOARD.md)
- [ADR-004: Hybrid Historical Storage](004-hybrid-historical-storage.md)
- [ADR-005: Raw Data Retention](005-raw-data-retention.md)
- [ADR-007: Indexed PostgreSQL Table](007-indexed-postgresql-table.md)
- [ADR-008: Unified PostgreSQL Storage](008-unified-postgresql-storage.md)

---

Reference implementation: Git commit 37dbe3e

Documentation note: Hourly granularity reflects the
original architectural decision. SQL, timestamp handling,
date restrictions and caching reflect the reference
implementation. Alternative comparisons and future
optimization strategies are retrospective explanations.
