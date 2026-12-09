
# ADR-005: Initial Seven-Day Raw Data Retention Strategy

## Metadata

- Decision status: Accepted — requires reassessment
- Implementation status: Not implemented
- Decision period: November 2026
- Decision owners: Paris Bike Flow team
- Related ADRs: ADR-004, ADR-006, ADR-007, ADR-008

## Context

Paris Bike Flow continuously collects live Vélib' station
availability observations.

The reference station count is approximately 1,526,
with a default collection interval of 60 seconds.

Without a retention strategy, the observation table
will continue growing over time.

Continuous database growth affects:

- Database storage requirements.
- Index size.
- Query performance.
- Backup and recovery duration.
- Database maintenance.
- Cloud infrastructure costs.

The original hybrid storage architecture required a balance
between detailed observation retention and long-term analytics.

## Original Decision

Retain seven days of raw observations in PostgreSQL
under the original hybrid storage strategy.

Preserve longer-term analytical information through
hourly aggregations.

Retain the original historical Parquet source files
for potential reprocessing.

The seven-day retention period was an initial engineering
decision rather than a measured production requirement.

## Estimated Data Growth

Assumptions:

- 1,526 stations per snapshot.
- One snapshot every 60 seconds.
- Continuous operation.
- Constant station count.
- No duplicate observations.
- No collection interruptions.

Calculation:

    Observations per day = 1526 × 60 × 24

    Observations per day = 2,197,440

| Retention period | Estimated observations |
|---|---:|
| 1 hour | 91,560 |
| 1 day | 2,197,440 |
| 7 days | 15,382,080 |
| 30 days | 65,923,200 |
| 90 days | 197,769,600 |
| 365 days | 802,065,600 |

These values represent theoretical growth,
not measured production ingestion volumes.

Actual growth depends on station count, collection duration,
source availability, processing failures and duplicate handling.

## Alternatives Considered

### Alternative 1: Unlimited Raw Data Retention

Retain all successfully ingested observations.

Advantages:

- Maximum analytical flexibility.
- Complete available observation history.
- No automated deletion complexity.
- Supports future analytical requirements.

Disadvantages:

- Continuous database growth.
- Increasing storage costs.
- Larger indexes.
- Potential performance degradation.
- Increasing backup and maintenance requirements.

### Alternative 2: Seven-Day Raw Data Retention

Retain detailed observations for seven days and
preserve longer-term hourly aggregates.

Advantages:

- More predictable raw data volume.
- Reduced operational storage requirements.
- Recent detailed observations remain available.
- Supports longer-term aggregated analytics.

Disadvantages:

- Older detailed observations become unavailable
  unless archived separately.
- Requires automated retention processing.
- Requires reliable aggregation before deletion.
- Seven days may be insufficient for future requirements.

This was the original selected alternative.

### Alternative 3: Extended Raw Data Retention

Retain raw observations for a longer period,
such as 30 or 90 days.

Advantages:

- Greater historical detail.
- Supports more flexible investigations.
- Provides additional forecasting input.

Disadvantages:

- Higher storage requirements.
- Larger indexes.
- Greater database maintenance workload.

### Alternative 4: Tiered Storage

Retain recent observations in PostgreSQL and archive
older observations in analytical or object storage.

Advantages:

- Preserves detailed historical observations.
- Separates operational and analytical workloads.
- Allows independent storage scaling.

Disadvantages:

- Additional infrastructure.
- More complex data lifecycle management.
- Additional archival and recovery workflows.
- Increased operational complexity.

## Original Architecture

```mermaid
flowchart LR
    A["Incoming Observations"] --> B[("Raw PostgreSQL Data")]
    B --> C["Hourly Aggregation"]
    C --> D[("Long-Term Hourly Statistics")]
    B --> E["Retention Evaluation"]
    E --> F["Remove Expired Raw Observations"]
```

This diagram represents the original retention concept.

It does not represent an implemented automated workflow.

## Rationale

The original seven-day retention strategy was intended
to limit operational database growth while preserving
recent detailed observations.

Hourly aggregates would provide longer-term historical
analytics without retaining every raw observation
in PostgreSQL.

At the reference collection rate, seven days of live
observations represent approximately 15.4 million rows.

This provides an initial estimate of the raw observation
volume under the proposed retention policy.

The retention period must ultimately be evaluated
against actual analytical requirements, database
performance and infrastructure costs.

## Positive Consequences

- More predictable raw data volume.
- Reduced long-term database storage requirements.
- Smaller operational indexes.
- Reduced historical query workload when using aggregates.
- Preservation of recent detailed observations.
- More explicit data lifecycle management.

## Negative Consequences

- Potential permanent loss of detailed live observations.
- Additional aggregation and retention workflows.
- Risk of deleting data before successful archival.
- Reduced flexibility for future historical analysis.
- Additional monitoring and testing requirements.
- Dependence on reliable retention scheduling.

## Current Implementation

The final MVP stores live and historical observations
in the same public.snapshots table.

MVP stands for Minimum Viable Product.

Approximately 59 million historical observations
were imported into PostgreSQL during project development.

The current architecture does not implement:

- Automated seven-day retention.
- Scheduled raw observation deletion.
- Automated archival of older live observations.
- A dedicated persistent hourly aggregation table.
- Source-specific retention policies.

Hourly historical summaries are calculated through SQL.

The original seven-day retention decision therefore
requires reassessment before implementation.

## Important Implementation Constraint

The final snapshots table does not contain a dedicated
source identifier distinguishing live observations
from imported historical observations.

A retention operation based only on observation age
could therefore delete imported historical records
as well as older live records.

The original seven-day policy must not be applied
indiscriminately to the unified snapshots table.

Furthermore, the original historical Parquet dataset
does not automatically contain newly collected live
observations.

Deleting live observations without first preserving
them elsewhere could result in permanent data loss.

## Safe Retention Workflow

A future retention implementation should follow
a controlled data lifecycle.

```mermaid
flowchart TD
    A["Identify Retention Candidates"] --> B["Verify Retention Policy"]
    B --> C["Archive Required Raw Observations"]
    C --> D["Generate Required Aggregates"]
    D --> E["Validate Archive and Aggregates"]
    E --> F{"Validation Successful?"}
    F -->|Yes| G["Remove Eligible Raw Observations"]
    F -->|No| H["Preserve Raw Data and Investigate"]
    G --> I["Record Retention Metrics"]
```

This workflow is a future proposal.

It is not part of the current implementation.

## Validation and Monitoring

Before introducing automated retention,
measure the current database size and growth rate.

### Database Size

```sql
SELECT pg_size_pretty(
    pg_database_size(current_database())
) AS database_size;
```

### Snapshot Table and Index Size

```sql
SELECT
    pg_size_pretty(
        pg_table_size('public.snapshots')
    ) AS table_size,
    pg_size_pretty(
        pg_indexes_size('public.snapshots')
    ) AS index_size,
    pg_size_pretty(
        pg_total_relation_size('public.snapshots')
    ) AS total_size;
```

### Observation Time Range

```sql
SELECT
    to_timestamp(MIN(src_ts)) AS earliest_observation,
    to_timestamp(MAX(src_ts)) AS latest_observation
FROM public.snapshots;
```

### Estimated Table Row Count

```sql
SELECT
    relname,
    n_live_tup AS estimated_rows
FROM pg_stat_user_tables
WHERE schemaname = 'public'
  AND relname = 'snapshots';
```

The estimated row count depends on PostgreSQL statistics
and is not an exact count.

These queries are read-only diagnostic examples.

They do not modify or delete observations.

Queries over large tables should still be evaluated
for their performance impact.

## Future Considerations

Before implementing a retention policy, the team should:

1. Measure actual daily ingestion volume.
2. Measure table and index growth.
3. Evaluate Cloud SQL storage costs.
4. Define historical analytical requirements.
5. Define separate live and historical retention rules.
6. Evaluate source provenance requirements.
7. Decide whether older live observations require archival.
8. Evaluate persistent hourly aggregation.
9. Test backup and restoration procedures.
10. Approve the revised retention policy.

Potential technical solutions include:

- Time-based PostgreSQL partitioning.
- PostgreSQL materialized views.
- Dedicated hourly aggregation tables.
- Scheduled archival workflows.
- Parquet archival in Google Cloud Storage.
- BigQuery for long-term analytical workloads.
- Automated database growth monitoring.

These are future architectural options,
not implemented MVP capabilities.

## References

- [System Architecture](../ARCHITECTURE.md)
- [Operational Runbook](../RUNBOOK.md)
- [ADR-004: Hybrid Historical Storage](004-hybrid-historical-storage.md)
- [ADR-006: Hourly Aggregations](006-hourly-aggregations.md)
- [ADR-007: Indexed PostgreSQL Table](007-indexed-postgresql-table.md)
- [ADR-008: Unified PostgreSQL Storage](008-unified-postgresql-storage.md)

---

Reference implementation: Git commit 37dbe3e

Documentation note: The seven-day retention period reflects
the original architectural decision. Growth estimates,
diagnostic queries and the proposed retention workflow
are retrospective engineering additions.

No automated deletion policy is currently implemented.
