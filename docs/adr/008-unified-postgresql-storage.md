
# ADR-008: Unified PostgreSQL Storage for the MVP

## Metadata

- Decision status: Proposed retrospective record — pending team approval
- Implementation status: Implemented
- Implementation period: November 2026
- Decision owners: Paris Bike Flow team
- Supersedes: ADR-003, ADR-004
- Requires reassessment of: ADR-005
- Related ADRs: ADR-001, ADR-002, ADR-006, ADR-007, ADR-009

## Context

Paris Bike Flow integrates two different data workloads:

1. Continuous live station availability ingestion.
2. Large-scale historical Parquet ingestion and analytics.

The project requires:

- Near-real-time station availability.
- Reliable streaming ingestion.
- Duplicate observation prevention.
- Historical data analysis.
- Interactive dashboard queries.
- Cloud-based database access.
- Independent team development.
- Manageable infrastructure costs.
- Delivery within a limited project timeline.

During development, the team evaluated PostgreSQL,
BigQuery and combinations of operational and
analytical storage.

The original architecture included four database
tables and a hybrid historical storage strategy.

The final architecture was simplified to reduce
integration and operational complexity.

## Decision

Use Google Cloud SQL for PostgreSQL as the shared
database for the Minimum Viable Product (MVP).

Store live and historical observations in a unified
database schema consisting of two core tables:

- public.stations
- public.snapshots

Use PostgreSQL for:

- Station metadata.
- Continuous live observation ingestion.
- Historical bulk ingestion.
- Duplicate prevention.
- Latest station availability queries.
- Historical time-range queries.
- Hourly historical aggregations.

BigQuery remains a potential future analytical
storage platform.

It is not part of the implemented MVP data path.

## Final Architecture

```mermaid
flowchart LR
    subgraph Live["Live Ingestion"]
        A["Smovengo API"] --> B["Python Producer"]
        B --> C["RabbitMQ"]
        C --> D["Python Consumer"]
    end

    subgraph History["Historical Ingestion"]
        E["Hugging Face"] --> F["Parquet Files"]
        F --> G["Historical Batch Loader"]
    end

    D --> DB[("Cloud SQL PostgreSQL")]
    G --> DB

    DB --> H["Live SQL Queries"]
    DB --> I["Historical SQL Aggregations"]

    H --> J["Streamlit Live Dashboard"]
    I --> K["Streamlit Historical Dashboard"]
```

The live and historical ingestion pipelines remain
independent while sharing the same database schema.

## Operational and Analytical Workloads

### OLTP — Online Transaction Processing

OLTP systems are designed primarily for transactional
operations, including:

- Frequent inserts and updates.
- Individual record retrieval.
- Transactional consistency.
- Database constraints.
- Concurrent operational access.

PostgreSQL supports these requirements and is
well suited to the project's streaming ingestion
and station-specific operational queries.

### OLAP — Online Analytical Processing

OLAP systems are designed primarily for analytical
operations, including:

- Large-scale data scans.
- Complex aggregations.
- Historical comparisons.
- Analytical reporting.
- Business intelligence workloads.

BigQuery is a managed analytical data warehouse
designed for large-scale analytical processing.

PostgreSQL can also support analytical workloads,
particularly when queries are selective, indexed
and appropriately bounded.

The distinction between OLTP and OLAP describes
workload characteristics rather than an absolute
restriction on database capabilities.

## Alternatives Considered

### Alternative A — PostgreSQL Only

Store live and historical observations in PostgreSQL.

Use indexed SQL queries for operational access
and historical analytics.

Advantages:

- One shared database.
- Consistent database schema.
- Transactional ingestion.
- Database-enforced uniqueness.
- Efficient station-specific queries.
- Simplified dashboard integration.
- Lower integration complexity.
- Familiar SQL development workflow.

Disadvantages:

- Shared operational and analytical resources.
- Continuous database and index growth.
- Potential contention between ingestion and analytics.
- Database capacity must be monitored.
- Large analytical scans may become expensive.

This is the selected MVP architecture.

### Alternative B — BigQuery Only

Store live and historical observations in BigQuery.

Use BigQuery for both current availability queries
and historical analytics.

Advantages:

- Managed analytical infrastructure.
- Scalable analytical processing.
- Efficient column-oriented storage.
- Support for large historical datasets.
- Integration with analytical and reporting tools.
- Reduced database server administration.

Disadvantages:

- Different ingestion and deduplication mechanisms.
- Primary and foreign key constraints are not enforced.
- Additional integration work for frequent live updates.
- Interactive query latency requires evaluation.
- Query and ingestion costs require monitoring.
- Less natural fit for frequent transactional operations.

BigQuery supports streaming ingestion, but its
operational characteristics differ from PostgreSQL.

This alternative was not selected for the MVP.

### Alternative C — PostgreSQL and BigQuery

Use PostgreSQL for operational workloads and
BigQuery for historical analytics.

Advantages:

- Separation of operational and analytical workloads.
- Independent analytical scaling.
- Reduced analytical pressure on PostgreSQL.
- Support for larger historical datasets.
- Foundation for advanced business intelligence.

Disadvantages:

- Two storage systems to maintain.
- Additional synchronization pipelines.
- Data consistency and freshness requirements.
- More complex access management.
- Additional infrastructure and processing costs.
- Greater implementation and testing effort.

This architecture remains a potential future option.

## Decision Comparison

| Criterion | PostgreSQL only | BigQuery only | Hybrid |
|---|---|---|---|
| Transactional ingestion | Strong fit | Different ingestion model | Strong fit |
| Enforced uniqueness | Supported | Not enforced | PostgreSQL side |
| Station-specific queries | Strong fit | Requires evaluation | Strong fit |
| Large analytical scans | Resource dependent | Strong fit | Strong fit |
| Infrastructure complexity | Lower | Moderate | Higher |
| Data synchronization | Not required between databases | Not required between databases | Required |
| MVP implementation effort | Lower | Additional integration | Higher |
| Independent analytical scaling | Limited | Supported | Supported |

This comparison is qualitative.

Actual performance and costs depend on workload,
configuration, pricing and query design.

## Rationale

PostgreSQL was selected because it provides a
practical balance between operational requirements,
historical analytics and implementation complexity.

The project primarily requires:

- Frequent observation insertion.
- Duplicate prevention.
- Current station availability.
- Station-specific historical analysis.
- Bounded hourly aggregations.

These requirements can be supported by a regular
PostgreSQL table with composite B-tree indexes.

Using one database also simplifies integration
between independently developed project components.

The decision prioritizes a working end-to-end
system before introducing additional infrastructure.

The historical dataset size alone does not establish
that a dedicated analytical warehouse is required.

Future architectural decisions should be based on
measured performance, scalability and cost.

## Final Database Model

```mermaid
erDiagram
    STATIONS ||--o{ SNAPSHOTS : "logical relationship"

    STATIONS {
        bigint station_id PK
        text station_code
        text name
        double latitude
        double longitude
        int capacity
        int observed_capacity
    }

    SNAPSHOTS {
        bigint src_ts
        bigint station_id
        smallint bikes
        smallint docks
        smallint mechanical
        smallint ebike
        bigint last_reported
        smallint is_installed
        smallint is_renting
        smallint is_returning
    }
```

The relationship between stations and snapshots
is logical.

The current snapshots schema does not enforce
a foreign key referencing stations.

Observation uniqueness is enforced through
a composite unique index.

## Station Metadata

The public.stations table stores station identity
and descriptive information.

The station_id column is the primary key.

Geographic coordinates and capacity values are
protected by database check constraints.

Separating station metadata from observations
reduces repeated descriptive information.

## Unified Observation Storage

The public.snapshots table stores both live
and imported historical observations.

Observation timestamps are represented as
Unix epoch seconds.

The logical observation identity is:

    station_id + src_ts

The schema defines:

```sql
CREATE UNIQUE INDEX IF NOT EXISTS uq_snapshots_station_ts
ON public.snapshots (station_id, src_ts);
```

This prevents multiple stored observations
with the same station identifier and timestamp.

## Live Data Ingestion

The live producer retrieves station availability
from the Smovengo API.

API stands for Application Programming Interface.

The producer publishes complete station snapshots
to RabbitMQ.

The consumer processes the messages and inserts
observations into public.snapshots.

Duplicate observations are handled using:

```sql
ON CONFLICT (station_id, src_ts) DO NOTHING
```

Message acknowledgment occurs after successful
database transaction completion.

Detailed delivery semantics are documented
in ADR-002.

## Historical Data Ingestion

The historical ingestion pipeline processes
Parquet files from Hugging Face.

The implemented loading approach includes:

1. Read and transform historical Parquet data.
2. Prepare observations for the shared schema.
3. Create a temporary PostgreSQL staging table.
4. Bulk load observations using PostgreSQL COPY.
5. Insert observations into public.snapshots.
6. Ignore existing observation keys.
7. Complete the database transaction.

```mermaid
flowchart LR
    A["Parquet Files"] --> B["Python Transformation"]
    B --> C["PostgreSQL COPY"]
    C --> D[("Temporary Staging Table")]
    D --> E["INSERT with ON CONFLICT"]
    E --> F[("public.snapshots")]
```

The historical loader uses the same observation
uniqueness strategy as the streaming consumer.

## Historical Ingestion Result

The historical ingestion guide records:

| Metric | Recorded result |
|---|---:|
| Newly inserted historical observations | 58,948,993 |
| Approximate historical dataset size | 59 million observations |

These figures describe the recorded historical
ingestion result during project development.

They do not represent the current live database
row count.

The database continues growing when live
streaming is active.

## Dashboard Integration

The Streamlit application uses the shared
PostgreSQL database for both dashboard views.

### Live Dashboard

The live dashboard retrieves the latest global
snapshot timestamp through station-specific
indexed lookups.

It displays station observations associated
with that snapshot timestamp.

No dedicated latest-status table is maintained.

### Historical Dashboard

The historical dashboard retrieves observations
for a selected station and date range.

PostgreSQL calculates hourly summaries using
SQL aggregation functions.

The application uses bounded queries and caching
to control analytical workload.

No persistent hourly aggregation table is
required by the current implementation.

## Data Integrity and Idempotency

Both ingestion pipelines use:

```sql
ON CONFLICT (station_id, src_ts) DO NOTHING
```

This provides database-level duplicate prevention
for the logical observation key.

However, duplicate prevention does not guarantee
that overlapping observations contain identical values.

If two sources provide different values for the
same station and timestamp, the existing record
is retained.

The current schema does not implement automatic
source-priority reconciliation.

## Data Provenance Limitation

The unified snapshots table does not include
a dedicated source identifier.

Consequently, the database cannot reliably
distinguish historical and live observations
using the observation schema alone.

This affects:

- Source-specific data quality analysis.
- Historical and live overlap investigation.
- Source-level auditing.
- Conflict reconciliation.
- Source-specific retention policies.
- Detailed data lineage.

The limitation is accepted as part of the
current implementation but should be reconsidered
if additional data sources are introduced.

## Positive Consequences

- Simplified database architecture.
- Unified live and historical observations.
- Reduced integration complexity.
- Shared observation schema.
- Database-enforced duplicate prevention.
- Efficient station-specific query patterns.
- Direct SQL-based historical analytics.
- Simplified dashboard database access.
- No cross-database synchronization pipeline.
- Lower initial infrastructure complexity.

## Negative Consequences

- Operational and analytical workloads share resources.
- Continuous observation and index growth.
- Potential contention during historical ingestion.
- No dedicated analytical warehouse.
- No persistent ingestion audit table.
- No explicit source provenance.
- No automated raw data retention.
- No persistent hourly aggregation table.
- No dedicated latest-status table.

These limitations represent architectural
trade-offs rather than automatically established
performance problems.

## Cost Considerations

PostgreSQL and BigQuery have different
infrastructure and pricing characteristics.

Cloud SQL costs may include:

- Database compute resources.
- Provisioned storage.
- Backup storage.
- Network traffic.
- High-availability configuration.

BigQuery costs may include:

- Analytical query processing.
- Storage.
- Streaming ingestion.
- Capacity-based compute resources.
- Network traffic where applicable.

A hybrid architecture may introduce costs
for both storage systems and synchronization.

No quantitative cost advantage is claimed
without a workload-specific cost analysis.

## Implementation

| Component | Implementation |
|---|---|
| Database platform | Google Cloud SQL for PostgreSQL |
| PostgreSQL reference version | 16.15 |
| Observation table | public.snapshots |
| Metadata table | public.stations |
| Observation uniqueness | station_id, src_ts |
| Live ingestion | streaming/consumer.py |
| Historical ingestion | ingest.py |
| Observation schema | database/schema.sql |
| Metadata schema | database/stations_schema.sql |
| Live queries | dashboard/live_queries.py |
| Historical queries | dashboard/history_queries.py |
| Hourly aggregation | database/hourly_snapshots.sql |
| Cloud deployment | docker-compose.cloud.yml |

BigQuery is not required by the implemented
cloud deployment data path.

Any remaining documentation describing BigQuery
as an implemented analytics database should
be updated to reflect the final architecture.

## Validation

The unified storage architecture should be
validated through:

- Successful live observation insertion.
- Successful historical bulk ingestion.
- Duplicate observation prevention.
- Station metadata availability.
- Live dashboard query correctness.
- Historical aggregation correctness.
- Database connectivity.
- Concurrent workload performance.
- Database and index storage monitoring.

### Database Structure

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;
```

### Observation Coverage

```sql
SELECT
    to_timestamp(MIN(src_ts)) AS earliest_observation,
    to_timestamp(MAX(src_ts)) AS latest_observation
FROM public.snapshots;
```

### Database Storage

```sql
SELECT
    pg_size_pretty(
        pg_total_relation_size('public.snapshots')
    ) AS snapshots_total_size;
```

These queries are diagnostic examples.

They do not represent newly executed measurements
or recorded performance test results.

## Future Architecture

A hybrid architecture may become appropriate
if analytical requirements grow substantially.

```mermaid
flowchart LR
    A["Live Streaming"] --> B[("PostgreSQL")]
    B --> C["Live Dashboard"]

    B -.-> D["Future Export or Replication Pipeline"]
    D -.-> E[("BigQuery")]

    F["Historical Parquet"] -.-> E
    E -.-> G["Advanced Historical Analytics"]
    E -.-> H["Business Intelligence"]
    E -.-> I["Forecasting"]
```

This diagram represents a possible future
architecture, not an implemented system.

## When to Introduce BigQuery

Reconsider BigQuery if measurements demonstrate:

- Increasing historical query latency.
- Large analytical scans affecting live ingestion.
- Significant growth in historical data volume.
- More complex cross-station analytical queries.
- Increasing concurrent analytical users.
- Long-term forecasting requirements.
- Business intelligence integration requirements.
- A need for independent analytical scaling.
- A favorable workload-specific cost comparison.

Introducing BigQuery would require additional
architectural decisions concerning:

- Data synchronization.
- Batch versus streaming transfer.
- Data freshness requirements.
- Source provenance.
- Deduplication.
- Schema evolution.
- Partitioning and clustering.
- Access control.
- Monitoring and failure recovery.
- Cost management.

## Architectural Principle

Use the simplest architecture that satisfies
the current functional and non-functional
requirements.

Introduce additional infrastructure when
measured workload characteristics justify it.

The selection of PostgreSQL for the MVP does
not prevent future adoption of BigQuery.

## References

- [System Architecture](../ARCHITECTURE.md)
- [Deployment Guide](../DEPLOYMENT.md)
- [Data Contract](../DATA_CONTRACT.md)
- [Historical Ingestion Guide](../../guide.md)
- [ADR-001: Separate Streaming and Batch](001-separate-streaming-and-batch.md)
- [ADR-002: RabbitMQ Delivery Semantics](002-rabbitmq-delivery-semantics.md)
- [ADR-003: Initial Database Design](003-initial-database-design.md)
- [ADR-004: Hybrid Historical Storage](004-hybrid-historical-storage.md)
- [ADR-005: Raw Data Retention](005-raw-data-retention.md)
- [ADR-006: Hourly Aggregations](006-hourly-aggregations.md)
- [ADR-007: Indexed PostgreSQL Table](007-indexed-postgresql-table.md)
- [ADR-009: Cloud Deployment](009-cloud-deployment.md)
- Cloud SQL documentation: https://cloud.google.com/sql/docs/postgres
- BigQuery documentation: https://cloud.google.com/bigquery/docs

---

Reference implementation: Git commit 37dbe3e

Documentation note: This ADR retrospectively records
the implemented unified PostgreSQL architecture.

The implementation is established by the repository
source code and recorded historical ingestion results.

The formal ADR approval remains subject to team review.

Alternative comparisons, architectural rationale and
future migration criteria are retrospective engineering
explanations.

No functional changes are included in this ADR.
