
# ADR-007: Regular Indexed PostgreSQL Table Instead of Partitioning

## Metadata

- Decision status: Accepted
- Implementation status: Implemented
- Decision period: November 2026
- Decision owners: Paris Bike Flow team
- Related ADRs: ADR-003, ADR-004, ADR-005, ADR-006, ADR-008

## Context

Paris Bike Flow processes a continuously growing
time-series dataset containing live and historical
Vélib' station availability observations.

The database must support:

- Continuous insertion of live observations.
- Bulk historical data ingestion.
- Duplicate observation prevention.
- Latest station availability queries.
- Station-specific historical queries.
- Time-range filtering.
- Hourly historical aggregations.
- Future data retention requirements.

During project planning, the team considered whether
to introduce PostgreSQL table partitioning or use
a regular table with appropriate indexes.

## Decision

Use a regular PostgreSQL observation table with
composite B-tree indexes.

Do not introduce table partitioning during the
initial Minimum Viable Product (MVP).

The final implementation stores observations in:

public.snapshots

The primary indexing strategy uses:

    (station_id, src_ts)

This column combination supports station-specific
timestamp queries and duplicate prevention.

Partitioning remains a potential future optimization.

## Alternatives Considered

### Alternative 1: Regular Table Without Indexes

Advantages:

- Simple database structure.
- Minimal index maintenance.
- Lower index storage requirements.

Disadvantages:

- Potentially expensive sequential scans.
- Poor scalability for selective historical queries.
- Expensive latest-observation retrieval.
- No index-based duplicate prevention.

This alternative does not adequately support
the expected query patterns.

### Alternative 2: Regular Indexed Table

Advantages:

- Simple database architecture.
- Efficient station-specific lookups.
- Efficient timestamp-range filtering.
- Support for latest-observation queries.
- Database-level uniqueness enforcement.
- Lower implementation complexity.

Disadvantages:

- Indexes consume additional storage.
- Indexes introduce write overhead.
- Large indexes require maintenance.
- Removing expired observations may become expensive.

This was the selected alternative.

### Alternative 3: Time-Based Partitioning

Divide observations into physical partitions
based on their timestamps.

For example:

- Monthly partitions.
- Weekly partitions.
- Daily partitions.

Advantages:

- Partition pruning for relevant time ranges.
- Easier removal of expired data partitions.
- Smaller individual partition indexes.
- Potentially easier maintenance of historical data.

Disadvantages:

- Additional database administration.
- Partition creation and management requirements.
- More complex schema migrations.
- Additional uniqueness constraints.
- Performance depends on query patterns.
- Queries without suitable partition filters may
  access multiple partitions.

Partitioning was deferred until justified by
measured workload and retention requirements.

## Implemented Database Structure

The observation table is defined in:

database/schema.sql

```sql
CREATE TABLE IF NOT EXISTS public.snapshots (
    src_ts BIGINT NOT NULL,
    station_id BIGINT NOT NULL,
    bikes SMALLINT,
    docks SMALLINT,
    mechanical SMALLINT,
    ebike SMALLINT,
    last_reported BIGINT,
    is_installed SMALLINT,
    is_renting SMALLINT,
    is_returning SMALLINT
);
```

The src_ts column stores observation timestamps
as Unix epoch seconds.

The table is not partitioned.

The station_id and src_ts columns form the
logical observation identity.

The snapshots table does not define a separate
primary key or foreign key constraint.

Observation uniqueness is enforced through
a unique composite index.

## Implemented Indexes

### Regular Composite Index

```sql
CREATE INDEX IF NOT EXISTS idx_snapshots_station_ts
ON public.snapshots (station_id, src_ts);
```

This index supports queries filtering by station
and observation timestamp.

### Unique Composite Index

```sql
CREATE UNIQUE INDEX IF NOT EXISTS uq_snapshots_station_ts
ON public.snapshots (station_id, src_ts);
```

This index prevents duplicate observations with
the same station identifier and timestamp.

Both indexes use PostgreSQL's default B-tree
index method.

## B-tree Indexes

A B-tree is a balanced tree-based index structure
that supports efficient ordered data access.

PostgreSQL B-tree indexes support operations
including:

- Equality comparisons.
- Range comparisons.
- Ordered retrieval.
- Forward index scans.
- Backward index scans.

A composite B-tree index contains multiple columns.

In this project, the indexed column order is:

    station_id, src_ts

The index is particularly suitable for queries
that identify a station and then retrieve
observations within a timestamp range.

## Why Column Order Matters

Consider the following query:

```sql
SELECT
    station_id,
    src_ts,
    bikes
FROM public.snapshots
WHERE station_id = 12345
  AND src_ts >= 1795305600
  AND src_ts < 1795392000
ORDER BY src_ts;
```

The composite index allows PostgreSQL to locate
the relevant station and then navigate its
timestamp range.

The station identifier and timestamps above
are illustrative query parameters.

The same index is generally less efficient for
queries filtering only by timestamp across
all stations.

Index design must therefore reflect the
application's actual query patterns.

## Live Dashboard Query Pattern

The live dashboard uses station-specific
latest-observation lookups.

The relevant query pattern is:

```sql
SELECT o.src_ts
FROM public.snapshots AS o
WHERE o.station_id = s.station_id
ORDER BY o.src_ts DESC
LIMIT 1;
```

PostgreSQL can use a backward scan of the
composite B-tree index to retrieve recent
observations for an individual station.

The implemented live query uses a LATERAL
subquery to retrieve the latest timestamp
for each known station.

It then calculates the latest global snapshot
timestamp and retrieves observations matching
that timestamp.

The implementation is defined in:

dashboard/live_queries.py

This approach avoids maintaining a separate
latest-status table.

Actual index usage depends on the PostgreSQL
query planner and database statistics.

## Historical Dashboard Query Pattern

Historical queries filter observations by:

- Station identifier.
- Inclusive start timestamp.
- Exclusive end timestamp.

The implemented filtering pattern is:

```sql
WHERE station_id = %(station_id)s
  AND src_ts >= %(start_ts)s
  AND src_ts < %(end_ts)s
```

The composite index matches this access pattern.

PostgreSQL then calculates hourly aggregates
from the selected observations.

Relevant implementation files:

- database/hourly_snapshots.sql
- dashboard/history_queries.py

The historical dashboard also limits individual
queries to a maximum date range of 31 days.

## Indexing and Idempotency

The unique composite index supports
idempotent database insertion.

The streaming consumer uses:

```sql
ON CONFLICT (station_id, src_ts) DO NOTHING
```

If the same observation is inserted again,
PostgreSQL detects the existing unique key
and ignores the duplicate insertion.

This supports safe processing of redelivered
RabbitMQ messages.

Indexing therefore serves two purposes:

1. Query performance.
2. Data integrity.

The unique index does not guarantee that
conflicting observations contain identical values.

## Indexing Versus Partitioning

| Aspect | Indexing | Partitioning |
|---|---|---|
| Primary purpose | Efficient data access | Physical data organization |
| Database structure | Additional index objects | Multiple physical partitions |
| Query optimization | Index scans | Partition pruning |
| Duplicate prevention | Unique indexes | Partition-compatible uniqueness |
| Retention | Row-level deletion | Partition-level removal |
| Implementation effort | Lower | Higher |
| Maintenance | Index maintenance | Partition and index maintenance |

Indexing and partitioning are complementary
rather than mutually exclusive.

A partitioned PostgreSQL table can also
contain indexes.

Partitioning does not automatically eliminate
the need for indexes.

## Rationale

The regular indexed table was selected to
reduce implementation complexity while
supporting the expected access patterns.

The live dashboard primarily requires recent
observations for individual stations.

The historical dashboard primarily requires
bounded timestamp ranges for selected stations.

Both query patterns are supported by the
composite index.

The project also requires database-level
duplicate prevention.

The unique composite index provides this
capability without requiring a separate
observation identifier.

The initial architecture therefore prioritizes
simplicity, data integrity and measurable
performance before introducing partitioning.

## Positive Consequences

- Simpler database schema.
- Lower implementation complexity.
- Efficient station-specific query patterns.
- Support for ordered timestamp retrieval.
- Database-level duplicate prevention.
- Support for live and historical ingestion.
- No partition scheduling requirements.
- Straightforward development and testing.

## Negative Consequences

- Continuous growth of the observation table.
- Continuous growth of indexes.
- Additional index maintenance during ingestion.
- Potentially expensive large-scale deletion.
- Increasing vacuum and maintenance requirements.
- Limited optimization for timestamp-only queries.
- Shared database resources for live and
  historical workloads.

## Identified Optimization Opportunity

The reference schema defines two indexes
on the same column combination:

- idx_snapshots_station_ts
- uq_snapshots_station_ts

The unique B-tree index can generally support
the same lookup patterns as the regular
B-tree index.

Maintaining both indexes may introduce
unnecessary overhead:

- Additional storage consumption.
- Additional index updates during insertion.
- Increased historical ingestion workload.
- Additional database maintenance.

The regular index is therefore a candidate
for future redundancy evaluation.

Before removing any index, the team should:

1. Inspect the deployed database indexes.
2. Compare index definitions.
3. Review index usage statistics.
4. Examine representative query execution plans.
5. Evaluate ingestion performance.
6. Test the proposed change outside production.
7. Approve and document a schema migration.

No index removal is included in this
documentation update.

## Validation and Performance Measurement

### Inspect Existing Indexes

```sql
SELECT
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'snapshots';
```

### Inspect Index Usage

```sql
SELECT
    indexrelname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch,
    pg_size_pretty(
        pg_relation_size(indexrelid)
    ) AS index_size
FROM pg_stat_user_indexes
WHERE schemaname = 'public'
  AND relname = 'snapshots'
ORDER BY idx_scan DESC;
```

Index usage statistics are cumulative and
may be affected by statistics resets.

A low scan count alone does not establish
that an index is unnecessary.

### Inspect Query Execution Plan

```sql
EXPLAIN
SELECT src_ts, bikes
FROM public.snapshots
WHERE station_id = 12345
ORDER BY src_ts DESC
LIMIT 1;
```

EXPLAIN displays the estimated execution plan
without executing the query.

For controlled performance measurements:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT src_ts, bikes
FROM public.snapshots
WHERE station_id = 12345
ORDER BY src_ts DESC
LIMIT 1;
```

EXPLAIN ANALYZE executes the query and reports
actual execution statistics.

Use an existing station identifier when
performing meaningful measurements.

These examples are read-only diagnostics.

They are not recorded performance test results.

## Future Considerations

Reconsider partitioning when measurements indicate:

- Excessive historical query latency.
- Significant database maintenance overhead.
- Expensive retention operations.
- Large index storage requirements.
- Increasing contention between workloads.
- Unacceptable ingestion performance.

Potential future optimizations include:

- Removing redundant indexes.
- Time-based range partitioning.
- PostgreSQL materialized views.
- Persistent hourly aggregation tables.
- Dedicated latest-status storage.
- BRIN indexes for suitable timestamp queries.
- Separate analytical storage using BigQuery.

BRIN stands for Block Range Index.

BRIN indexes may be useful for large tables
where physical row ordering correlates with
the indexed timestamp.

Their effectiveness must be measured.

If time-based partitioning is introduced,
the existing unique key must remain compatible
with PostgreSQL partitioning requirements.

The current unique key includes src_ts,
which is a potential time partitioning column.

A migration would still require careful
planning and validation.

## References

- [System Architecture](../ARCHITECTURE.md)
- [ADR-003: Initial Database Design](003-initial-database-design.md)
- [ADR-005: Raw Data Retention](005-raw-data-retention.md)
- [ADR-006: Hourly Aggregations](006-hourly-aggregations.md)
- [ADR-008: Unified PostgreSQL Storage](008-unified-postgresql-storage.md)
- PostgreSQL Indexes: https://www.postgresql.org/docs/16/indexes.html
- PostgreSQL Partitioning: https://www.postgresql.org/docs/16/ddl-partitioning.html

---

Reference implementation: Git commit 37dbe3e

Documentation note: The regular indexed table reflects
the accepted architectural decision. Index definitions
and query patterns reflect the reference implementation.

Alternative comparisons, diagnostic queries and future
optimization recommendations are retrospective additions.

No functional database changes are included.
