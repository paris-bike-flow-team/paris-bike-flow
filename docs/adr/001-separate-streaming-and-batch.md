
# ADR-001: Separate Streaming and Batch Ingestion

## Metadata

- Decision status: Accepted
- Implementation status: Implemented
- Decision period: November 2026
- Decision owners: Paris Bike Flow team
- Related ADRs: ADR-002, ADR-008

## Context

Paris Bike Flow integrates two different data sources:

1. Live Vélib' station availability from the Smovengo API
   (Application Programming Interface).
2. Historical Vélib' observations stored in Parquet files
   and distributed through Hugging Face.

These sources have different characteristics.

| Characteristic | Live data | Historical data |
|---|---|---|
| Arrival pattern | Continuous polling | Existing files |
| Processing mode | Near-real-time streaming | Batch processing |
| Data volume | One station snapshot per iteration | Tens of millions of observations |
| Latency requirement | Low | Less time-sensitive |
| Processing method | Message-based ingestion | Bulk database loading |
| Primary purpose | Current bike availability | Historical analytics |

Using a single ingestion mechanism for both sources would introduce
unnecessary complexity and potentially affect live data availability.

## Decision

Implement two independent ingestion pipelines that write observations
into a shared PostgreSQL database.

### Live Streaming Pipeline

```mermaid
flowchart LR
    A["Smovengo API"] --> B["Python Producer"]
    B --> C["RabbitMQ"]
    C --> D["Python Consumer"]
    D --> E[("PostgreSQL")]
```

The producer periodically retrieves station availability and publishes
one complete snapshot to RabbitMQ.

The consumer processes the snapshot and writes observations into
PostgreSQL.

### Historical Batch Pipeline

```mermaid
flowchart LR
    A["Hugging Face"] --> B["Parquet Files"]
    B --> C["Python Batch Loader"]
    C --> D["Staging Table"]
    D --> E[("PostgreSQL")]
```

The historical loader downloads and processes Parquet files and uses
PostgreSQL bulk-loading operations to ingest historical observations.

### Combined Architecture

```mermaid
flowchart LR
    subgraph Streaming["Live Streaming"]
        A["Smovengo API"] --> B["Producer"]
        B --> C["RabbitMQ"]
        C --> D["Consumer"]
    end

    subgraph Batch["Historical Batch"]
        F["Hugging Face"] --> G["Parquet Files"]
        G --> H["Batch Loader"]
    end

    D --> DB[("PostgreSQL")]
    H --> DB
    DB --> I["Live Dashboard"]
    DB --> J["Historical Dashboard"]
```

## Alternatives Considered

### Alternative 1: Single Batch Pipeline

Process both live and historical data through scheduled batch jobs.

Advantages:

- Simpler initial architecture.
- Fewer infrastructure components.
- Easier deployment.

Disadvantages:

- Reduced responsiveness for live availability.
- Less separation between ingestion workloads.
- Historical processing could delay live updates.

### Alternative 2: Single Streaming Pipeline

Process both live and historical observations through RabbitMQ.

Advantages:

- Common message-processing mechanism.
- Consistent ingestion interface.

Disadvantages:

- Unnecessary message serialization for historical files.
- Additional message broker overhead.
- Potentially large historical message backlog.
- Less efficient than PostgreSQL bulk loading for existing files.

### Alternative 3: Separate Streaming and Batch Pipelines

Use a dedicated processing mechanism for each source.

Advantages:

- Independent ingestion lifecycles.
- Efficient historical bulk loading.
- Near-real-time live processing.
- Independent development and testing.

Disadvantages:

- More components to maintain.
- Shared schema compatibility must be maintained.
- Separate failure-handling mechanisms are required.

Selected alternative: Alternative 3.

## Rationale

The selected architecture matches the processing mechanism to
the characteristics of each data source.

Live data requires frequent collection and asynchronous processing.

Historical data benefits from efficient file processing and bulk
database operations.

Separating these workloads also allows team members to develop,
test and maintain ingestion components independently.

Both pipelines use a common database schema to make observations
available to the dashboard.

## Positive Consequences

- Separation of ingestion responsibilities.
- Efficient processing of historical data.
- Reduced coupling between ingestion components.
- Independent testing and development.
- Independent recovery of ingestion processes.
- Shared access to live and historical observations.
- Easier extension of individual pipelines.

## Negative Consequences

- Two ingestion implementations must be maintained.
- Both pipelines must follow a compatible data contract.
- Timestamp normalization must remain consistent.
- Duplicate observations must be handled correctly.
- Both pipelines compete for shared PostgreSQL resources.
- Independent pipelines do not guarantee workload isolation
  at the database level.

## Implementation

| Component | Implementation |
|---|---|
| Live data collection | streaming/producer.py |
| Message broker | RabbitMQ |
| Live database ingestion | streaming/consumer.py |
| Historical ingestion | ingest.py |
| Shared database schema | database/schema.sql |
| Station metadata schema | database/stations_schema.sql |
| Live visualization | dashboard/live.py |
| Historical visualization | dashboard/history.py |

The live producer uses a configurable polling interval,
with a default delay of 60 seconds.

The historical ingestion implementation uses Parquet files,
Polars and PostgreSQL bulk-loading operations.

Both pipelines ultimately write observations into the
public.snapshots table.

Station metadata is stored separately in public.stations.

The final unified database design is documented in ADR-008.

## Validation

The decision can be validated by confirming that:

- The live producer operates independently of historical ingestion.
- The consumer inserts live observations into PostgreSQL.
- Historical Parquet files can be processed separately.
- Both ingestion pipelines produce compatible database records.
- The live dashboard retrieves current observations.
- The historical dashboard retrieves historical observations.
- Historical ingestion is not required to start live streaming.

## Future Considerations

Reconsider or extend this architecture if:

- Historical ingestion significantly affects live query performance.
- Streaming throughput exceeds the capacity of the current consumer.
- Analytical workloads require independent scaling.
- Additional real-time data sources are introduced.
- Historical backfills require dedicated orchestration.
- Operational and analytical storage need to be separated.

Potential future extensions include:

- Workflow orchestration using Apache Airflow.
- Separate analytical storage using BigQuery.
- Dedicated historical processing resources.
- Automated historical backfills.
- Centralized monitoring of both ingestion pipelines.

These are potential extensions, not implemented MVP capabilities.

## References

- [System Architecture](../ARCHITECTURE.md)
- [Data Contract](../DATA_CONTRACT.md)
- [ADR-002: RabbitMQ Delivery Semantics](002-rabbitmq-delivery-semantics.md)
- [ADR-008: Unified PostgreSQL Storage](008-unified-postgresql-storage.md)

---

Reference implementation: Git commit 37dbe3e
