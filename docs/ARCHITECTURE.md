
# Paris Bike Flow — System Architecture

## 1. Overview

Paris Bike Flow is an end-to-end data engineering platform that collects, processes, stores and visualizes bicycle-sharing data from the Vélib' Métropole network in Paris.

The platform combines near-real-time station availability with historical observations to provide operational visibility and historical analytics through an interactive dashboard.

The project demonstrates:

- Streaming data ingestion.
- Batch data ingestion.
- Message-oriented architecture.
- Cloud infrastructure and containerized deployment.
- Relational database design.
- Idempotent data processing.
- Data freshness monitoring.
- Historical analytics.
- Interactive data visualization.

The current architecture represents our MVP (Minimum Viable Product), designed to balance reliability, maintainability, infrastructure cost and implementation complexity.

## 2. Architecture Objectives

| Objective | Architectural approach |
|---|---|
| Near-real-time availability | Configurable API polling, every 60 seconds by default |
| Separation of responsibilities | Independent producer, consumer and dashboard services |
| Reliable message delivery | Durable RabbitMQ queue, persistent messages and manual acknowledgments |
| Duplicate prevention | Unique database index and idempotent inserts |
| Historical analytics | Batch ingestion and SQL-based aggregations |
| Data freshness | Collection and source-reported timestamps |
| Reproducibility | Docker and Docker Compose |
| Secure connectivity | Cloud SQL Auth Proxy and environment-based configuration |
| Maintainability | Modular Python components and shared database schema |
| Cost efficiency | Shared PostgreSQL database for operational and analytical workloads |

## 3. High-Level Architecture

```mermaid
flowchart LR
    subgraph Sources["External Data Sources"]
        API["Vélib' Station Status API"]
        META["Vélib' Station Information API"]
        HF["Hugging Face Historical Parquet"]
    end

    subgraph Streaming["Streaming Pipeline"]
        P["Python Producer"]
        MQ["RabbitMQ"]
        C["Python Consumer"]
    end

    subgraph Batch["Batch Pipeline"]
        I["Historical Ingestion"]
        S["Station Metadata Loader"]
    end

    subgraph Storage["Google Cloud SQL"]
        DB[("PostgreSQL")]
    end

    subgraph Presentation["Presentation Layer"]
        L["Live Dashboard"]
        H["Historical Dashboard"]
    end

    API --> P
    P --> MQ
    MQ --> C
    C --> DB
    HF --> I
    I --> DB
    META --> S
    S --> DB
    DB --> L
    DB --> H
    L --> U["User"]
    H --> U
```

The architecture consists of four primary layers:

1. Data sources.
2. Streaming and batch ingestion.
3. Persistent data storage.
4. Analytics and visualization.

The streaming and batch pipelines operate independently but write observations into a shared PostgreSQL schema.

This separation allows historical ingestion and live data collection to evolve independently while maintaining a consistent data model.

## 4. Technology Stack

| Technology | Responsibility |
|---|---|
| Python | Data collection, transformation and application logic |
| Requests | HTTP requests to external APIs |
| RabbitMQ | Message buffering and asynchronous communication |
| Pika | Python client for RabbitMQ |
| PostgreSQL | Persistent operational and historical storage |
| Psycopg | Python PostgreSQL database connectivity |
| Pandas | Data transformation and dashboard processing |
| Parquet | Historical columnar data format |
| Hugging Face | Historical dataset distribution |
| Streamlit | Interactive dashboard |
| Docker | Application containerization |
| Docker Compose | Multi-container service orchestration |
| Google Compute Engine | Cloud virtual machine hosting |
| Google Cloud SQL | Managed PostgreSQL database |
| Cloud SQL Auth Proxy | Secure Cloud SQL connectivity |
| Google Secret Manager | Historical ingestion credential retrieval |
| Git and GitHub | Version control and team collaboration |
| Pytest | Automated testing |

## 5. Data Sources

### 5.1 Live Station Availability

Source: Vélib' Métropole Open Data API (Application Programming Interface).

Endpoint:

https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole/station_status.json

The endpoint provides station-level availability information, including:

- Station identifier.
- Available bicycles.
- Available docking spaces.
- Mechanical bicycles.
- Electric bicycles.
- Operational status.
- Last reported timestamp.

The producer polls the endpoint at a configurable interval, with a default delay of 60 seconds between polling iterations.

This is a polling-based near-real-time pipeline rather than a continuous event stream originating directly from individual bicycle stations.

### 5.2 Station Metadata

Endpoint:

https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole/station_information.json

Station metadata provides descriptive and geographical information used by the dashboard.

Examples include:

- Station identifier.
- Station code.
- Station name.
- Latitude.
- Longitude.
- Station capacity.

Station metadata is stored separately from time-series observations to avoid repeatedly storing descriptive information.

### 5.3 Historical Data

Dataset:

https://huggingface.co/datasets/angelosaadeh/velib

Historical observations are distributed as Parquet files.

Parquet is a column-oriented storage format suitable for analytical datasets because it supports efficient compression and column-level access.

The historical ingestion pipeline transforms these observations into the shared PostgreSQL schema.

## 6. Streaming Architecture

### 6.1 Streaming Components

| Component | Source file |
|---|---|
| API polling and message publishing | `streaming/producer.py` |
| Message consumption and database insertion | `streaming/consumer.py` |
| Message broker | RabbitMQ |
| Database schema | `database/schema.sql` |

### 6.2 Streaming Sequence

```mermaid
sequenceDiagram
    participant API as Velib API
    participant P as Producer
    participant MQ as RabbitMQ
    participant C as Consumer
    participant DB as PostgreSQL

    loop Configurable polling interval
        P->>API: Request station availability
        API-->>P: Return station records
        P->>P: Create UTC snapshot timestamp
        P->>MQ: Publish persistent snapshot message
        MQ->>C: Deliver snapshot
        C->>C: Parse and transform observations
        C->>DB: Begin transaction
        C->>DB: Insert observations
        DB->>DB: Ignore duplicate keys
        C->>DB: Commit transaction
        DB-->>C: Transaction completed
        C->>MQ: Acknowledge message
    end
```

UTC stands for Coordinated Universal Time.

### 6.3 Producer

The producer is responsible for collecting station availability and publishing complete snapshots.

Its responsibilities include:

1. Requesting station availability from the external API.
2. Applying a 15-second HTTP request timeout.
3. Extracting station records from the JSON response.
4. Generating a timezone-aware collection timestamp.
5. Packaging all station observations into one message.
6. Serializing the message as JSON.
7. Publishing the message to RabbitMQ.
8. Logging collection and publishing activity.

JSON stands for JavaScript Object Notation.

The polling interval is configured through:

`STREAMING_INTERVAL_SECONDS`

The default value is 60 seconds.

The actual time between snapshots also includes API request and publishing time.

### 6.4 Snapshot Message Design

The producer publishes one message containing the complete station snapshot rather than publishing an individual message for each station.

Illustrative message:

```json
{
  "observed_at": "2026-11-26T12:00:00+00:00",
  "stations": [
    {
      "station_id": 12345,
      "num_bikes_available": 12,
      "num_docks_available": 8,
      "num_bikes_available_types": [
        {
          "mechanical": 7
        },
        {
          "ebike": 5
        }
      ],
      "last_reported": 1795694400,
      "is_installed": 1,
      "is_renting": 1,
      "is_returning": 1
    }
  ]
}
```

The example values are illustrative and do not represent an actual station observation.

Advantages of snapshot-based messaging:

- Reduced message publishing overhead.
- Consistent collection timestamp across station observations.
- Straightforward transaction boundaries.
- Simplified snapshot-level processing.
- Easier monitoring of observations per collection cycle.

Trade-offs:

- Larger individual messages.
- A malformed station record can cause the entire snapshot to be rejected.
- Less granular retry and failure isolation.

### 6.5 RabbitMQ

RabbitMQ acts as an intermediary between data collection and database ingestion.

Queue configuration:

| Property | Value |
|---|---|
| Queue name | `velib_snapshots` |
| Queue durability | Enabled |
| Message persistence | Enabled |
| Consumer acknowledgment | Manual |
| Consumer prefetch count | 1 |

The producer and consumer do not need to execute at the same speed.

RabbitMQ can buffer successfully accepted messages while the consumer is temporarily unavailable, subject to available broker resources.

This reduces coupling between the external API and PostgreSQL.

### 6.6 Consumer

The consumer is responsible for converting snapshot messages into database observations.

Its responsibilities include:

- Parsing incoming JSON messages.
- Validating required fields and timestamps.
- Converting timestamps into Unix seconds.
- Extracting mechanical and electric bicycle counts.
- Preserving missing optional values as null.
- Preparing one database row per station.
- Inserting observations within a PostgreSQL transaction.
- Preventing duplicate observations.
- Acknowledging messages after successful commits.
- Logging inserted and duplicate observation counts.

The consumer supports local and cloud PostgreSQL configurations through the `POSTGRES_TARGET` environment variable.

## 7. Reliability and Delivery Semantics

### 7.1 Transactional Processing

Each snapshot is processed within a PostgreSQL transaction.

The message is acknowledged only after the transaction completes successfully.

This prevents the consumer from intentionally acknowledging a message before its observations have been committed.

### 7.2 Idempotency

Idempotency means that processing the same observation multiple times does not create additional database records.

The database enforces uniqueness using:

```sql
CREATE UNIQUE INDEX IF NOT EXISTS uq_snapshots_station_ts
ON public.snapshots (station_id, src_ts);
```

The consumer inserts observations using:

```sql
ON CONFLICT (station_id, src_ts) DO NOTHING
```

If a message is redelivered after a successful database commit, existing observations are ignored.

The same duplicate-prevention mechanism is used by the historical ingestion pipeline.

### 7.3 Failure Handling

```mermaid
flowchart TD
    A["Receive snapshot"] --> B{"Valid message?"}
    B -->|No| C["Reject without requeue"]
    B -->|Yes| D["Insert within transaction"]
    D --> E{"Commit successful?"}
    E -->|Yes| F["Acknowledge message"]
    E -->|No| G["Requeue message"]
    G --> H["Stop consumer"]
    H --> I["Container restart policy"]
```

Current failure-handling behavior:

| Scenario | Behavior |
|---|---|
| External API request fails | Producer logs the error and continues polling |
| RabbitMQ publishing error | Producer logs the error and continues polling |
| Invalid snapshot | Consumer rejects the message without requeueing |
| PostgreSQL insertion failure | Transaction fails, message is requeued and consumption stops |
| Duplicate observation | Existing record is preserved |
| Successful transaction | Consumer acknowledges the message |

The cloud deployment uses the Docker restart policy `unless-stopped`.

### 7.4 Delivery Guarantees and Limitations

The consumer is designed around at-least-once processing semantics for messages accepted by RabbitMQ.

Idempotent database writes protect against duplicate observations caused by redelivery.

However, the current implementation does not provide a complete end-to-end at-least-once delivery guarantee because publisher confirmations and durable producer-side retries are not implemented.

The platform does not claim exactly-once message delivery.

The following reliability enhancements are planned:

- Publisher confirmations.
- Bounded retries.
- Exponential backoff.
- Dead-letter queue.
- Extended failure-recovery integration tests.

A dead-letter queue (DLQ) retains rejected or repeatedly failing messages for investigation and potential recovery.

These enhancements are not part of the current implementation.

## 8. Historical Batch Architecture

### 8.1 Batch Processing Flow

```mermaid
flowchart TD
    A["Hugging Face Dataset"]
    B["Download Parquet Files"]
    C["Transform Observations"]
    D["Temporary Staging Table"]
    E["PostgreSQL COPY"]
    F["Insert into snapshots"]
    G["Unique Index"]
    H[("Shared PostgreSQL Storage")]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
```

The historical pipeline is implemented in `ingest.py`.

Its responsibilities include:

1. Downloading historical Parquet files.
2. Reading and transforming historical observations.
3. Aligning historical columns with the shared database schema.
4. Creating a temporary PostgreSQL staging table.
5. Bulk-loading observations using PostgreSQL COPY.
6. Inserting observations into the target table.
7. Ignoring duplicate observation keys.
8. Reporting ingestion progress.

### 8.2 Bulk Loading Strategy

Historical ingestion uses PostgreSQL COPY rather than executing an individual INSERT statement for every observation.

This approach reduces database communication overhead and is better suited to large batch imports.

Temporary staging tables allow observations to be loaded efficiently before applying duplicate prevention to the final table.

Each file is processed within its own transaction.

### 8.3 Independent Ingestion Paths

The historical ingestion process does not pass through RabbitMQ.

This is intentional.

Historical files are processed as batch workloads, while live station availability is processed through the streaming pipeline.

Separating these workloads avoids introducing unnecessary message broker overhead during large historical imports.

Both pipelines share the same final observation schema.

## 9. Database Architecture

### 9.1 Shared PostgreSQL Storage

The platform uses PostgreSQL for both live and historical observations.

The managed cloud database is hosted on Google Cloud SQL.

The two principal tables are:

- `public.stations`
- `public.snapshots`

### 9.2 Entity Relationship Diagram

```mermaid
erDiagram
    STATIONS ||..o{ SNAPSHOTS : "logical station relationship"

    STATIONS {
        bigint station_id PK
        text station_code
        text name
        double latitude
        double longitude
        integer capacity
        integer observed_capacity
    }

    SNAPSHOTS {
        bigint station_id "Composite unique key"
        bigint src_ts "Composite unique key"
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

ERD stands for Entity Relationship Diagram.

The relationship between the tables is logical.

The current schema does not declare a foreign key constraint between `snapshots.station_id` and `stations.station_id`.

The snapshots table uses a composite unique index rather than a declared primary key.

### 9.3 Stations Table

The stations table stores descriptive and geographical metadata.

One record represents one station.

The station identifier is the primary key.

Database constraints validate geographical coordinate ranges and non-negative capacity values.

### 9.4 Snapshots Table

The snapshots table stores time-series observations.

One record represents the availability and operational status of one station at one observation timestamp.

The combination of station identifier and observation timestamp uniquely identifies an observation.

### 9.5 Timestamp Semantics

| Field | Meaning |
|---|---|
| `src_ts` | Observation or collection timestamp, stored as Unix seconds |
| `last_reported` | Timestamp reported by the source station |

For live data, `src_ts` is derived from the producer's collection timestamp.

For historical data, it is derived from the historical dataset's observation timestamp.

These timestamps serve different purposes and should not be treated as interchangeable.

### 9.6 Indexing Strategy

The current schema defines indexes on:

`(station_id, src_ts)`

These indexes support:

- Duplicate prevention.
- Station-specific historical queries.
- Time-range filtering.
- Latest-observation retrieval.
- Historical aggregation.

Both a regular index and a unique index currently exist on the same column combination.

Potential index redundancy should be evaluated separately using query execution plans and database measurements.

### 9.7 Data Provenance

The current shared snapshots schema does not include a dedicated source-provenance column.

Therefore, individual observations cannot be reliably classified as historical or live based on the stored schema alone.

When two observations share the same station identifier and timestamp, the existing record is preserved.

No source-priority rule is currently implemented.

## 10. Dashboard Architecture

### 10.1 Application Structure

The dashboard is implemented using Streamlit.

Application entry point:

`dashboard/app.py`

The application provides two main views:

- Live station availability.
- Historical station analytics.

```mermaid
flowchart TD
    A["Streamlit Application"]
    A --> B["Live Dashboard"]
    A --> C["Historical Dashboard"]

    B --> D["Latest Station Queries"]
    B --> E["Freshness Calculation"]
    B --> F["Interactive Map"]
    B --> G["Search and Filters"]

    C --> H["Historical Queries"]
    C --> I["Hourly Aggregations"]
    C --> J["Charts and CSV Export"]

    D --> K["Shared Database Module"]
    H --> K
    K --> L[("PostgreSQL")]
```

CSV stands for Comma-Separated Values.

### 10.2 Live Dashboard

The live dashboard retrieves station observations associated with the latest available snapshot timestamp and joins them with station metadata.

The live view supports:

- Interactive station map.
- Station availability.
- Mechanical and electric bicycle counts.
- Available docking spaces.
- Station search.
- Station filters.
- Operational status.
- Data freshness indicators.

The latest-snapshot query uses station-specific index lookups to identify the latest observation timestamp.

Stations without observations at the selected timestamp may be absent from the result.

### 10.3 Data Freshness

Data freshness is calculated using the difference between the current UTC time and the observation timestamp.

| Status | Pipeline age |
|---|---|
| Fresh | 0–120 seconds |
| Delayed | More than 120 and up to 300 seconds |
| Stale | More than 300 seconds |
| Unknown | Missing or negative age |

The dashboard distinguishes pipeline freshness from source-reported age.

Pipeline freshness indicates how recently an observation was collected.

Source-reported age indicates how recently the external station reported its status.

A recently collected observation does not necessarily mean the station itself has recently reported new information.

### 10.4 Historical Dashboard

The historical dashboard performs station-specific analytical queries against the shared snapshots table.

Historical analytics include:

- Hourly average bicycle availability.
- Minimum and maximum bicycle availability.
- Dock availability.
- Mechanical and electric bicycle availability.
- Historical charts.
- CSV export.

Historical aggregation is performed on demand using SQL.

The current implementation does not require a separate precomputed hourly aggregation table.

### 10.5 Query Protection and Caching

The shared dashboard database module provides:

| Setting | Value |
|---|---|
| Connection timeout | 5 seconds |
| SQL statement timeout | 15 seconds |
| Transaction mode | Read-only |
| Database session timezone | UTC |
| Maximum historical date range | 31 days |
| Historical result cache | 60 seconds |
| Station metadata cache | 300 seconds |
| Station date-boundary cache | 300 seconds |

These measures help limit expensive queries and reduce unnecessary database requests.

Missing hourly observations are represented as gaps rather than automatically being interpreted as zero availability.

## 11. Cloud Deployment Architecture

The cloud deployment runs on Google Cloud Platform (GCP).

The main application services are hosted on a Google Compute Engine virtual machine (VM).

PostgreSQL is hosted separately using Google Cloud SQL.

```mermaid
flowchart TB
    U["User Browser"]
    API["Velib Open Data API"]

    subgraph GCP["Google Cloud Platform"]
        subgraph VM["Compute Engine VM"]
            subgraph Docker["Docker Compose Network"]
                P["Producer"]
                MQ["RabbitMQ"]
                C["Consumer"]
                D["Streamlit Dashboard"]
                PX["Cloud SQL Auth Proxy"]
                V[("RabbitMQ Persistent Volume")]
            end
        end

        DB[("Cloud SQL PostgreSQL")]
    end

    API --> P
    P --> MQ
    MQ --> C
    MQ --- V
    C --> PX
    D --> PX
    PX --> DB
    U -->|"SSH Tunnel"| D
```

SSH stands for Secure Shell.

### 11.1 Cloud Services

The cloud Docker Compose configuration defines five services.

| Service | Responsibility |
|---|---|
| `cloud-sql-proxy` | Cloud SQL connectivity |
| `rabbitmq` | Message broker |
| `producer` | Live API collection |
| `consumer` | Database ingestion |
| `dashboard` | User-facing application |

RabbitMQ uses a persistent Docker volume.

The producer, consumer and dashboard share the application image but execute different commands.

This avoids maintaining separate application images for each Python service.

### 11.2 Local Development

The repository also provides a local Docker Compose configuration.

Local development allows application components to be developed and tested without requiring access to the deployed cloud environment.

The application supports local and cloud database configurations through environment variables.

### 11.3 Network Exposure

The cloud configuration binds the Streamlit dashboard port to the VM's loopback interface:

`127.0.0.1:8501`

The RabbitMQ management interface is also bound to loopback:

`127.0.0.1:15672`

These services are not directly exposed through public host port bindings in the current cloud configuration.

Remote dashboard access is provided through SSH port forwarding.

## 12. Security Architecture

The project uses the following security mechanisms:

- Environment-based credential configuration.
- Cloud SQL Auth Proxy.
- Google Cloud identity-based authentication for cloud services.
- Google Secret Manager integration in historical ingestion.
- Database authentication.
- Read-only dashboard transactions.
- Restricted host port bindings.
- Exclusion of local secret files from version control.

The Cloud SQL Auth Proxy provides authenticated, encrypted connectivity to Cloud SQL.

Cloud authorization and PostgreSQL database authentication are separate security mechanisms.

IAM stands for Identity and Access Management.

IAM permissions control access to Google Cloud resources, while PostgreSQL roles and privileges control access to database objects.

Read-only dashboard transactions provide an additional application-level protection but do not replace database-level least-privilege permissions.

The current cloud Compose configuration uses the same database credential variables for the consumer and dashboard.

Separate least-privilege application database accounts are recommended as a future security improvement.

Credentials, passwords and private keys must never be included in project documentation or committed to Git.

## 13. Architectural Decisions and Trade-offs

### 13.1 RabbitMQ Instead of Direct Database Writes

Decision:

Use RabbitMQ between the producer and consumer.

Rationale:

- Decouple data collection from database ingestion.
- Buffer accepted messages during temporary consumer interruptions.
- Support message acknowledgment and redelivery.
- Allow producer and consumer components to evolve independently.

Trade-off:

RabbitMQ introduces an additional service that requires configuration, monitoring and maintenance.

### 13.2 PostgreSQL Instead of Separate Analytical Storage

Decision:

Use a shared PostgreSQL database for live and historical observations.

Rationale:

- Simplify infrastructure.
- Maintain a consistent data model.
- Avoid synchronization between multiple databases.
- Support relational joins and indexed queries.
- Reduce initial implementation and operational complexity.

Trade-off:

Large analytical workloads may compete with live ingestion for database resources.

BigQuery was considered as a dedicated analytical platform but is not part of the current implementation.

It remains a possible future extension if analytical workloads exceed the practical capacity of the current architecture.

### 13.3 On-Demand Aggregations

Decision:

Calculate hourly historical metrics when requested.

Rationale:

- Avoid maintaining an additional aggregation pipeline.
- Reduce data synchronization complexity.
- Keep analytical results based on the shared observations table.
- Support bounded station-specific queries.

Trade-off:

Repeated or large analytical queries can increase database load.

Caching and query limits help reduce this impact.

Precomputed aggregations may become appropriate as workload increases.

### 13.4 Docker Compose Instead of Kubernetes

Decision:

Use Docker Compose for application deployment.

Rationale:

- Small number of application services.
- Single-VM deployment.
- Straightforward local and cloud configuration.
- Lower operational complexity.
- Reproducible containerized execution.

Trade-off:

The current deployment does not provide multi-node orchestration, automatic horizontal scaling or infrastructure-level high availability.

Kubernetes may be considered if future requirements justify its additional complexity.

### 13.5 Streamlit Instead of a Custom Web Application

Decision:

Use Streamlit for the presentation layer.

Rationale:

- Rapid dashboard development.
- Direct Python integration.
- Convenient data visualization.
- Reduced frontend development overhead.
- Suitable for an analytical MVP.

Trade-off:

A dedicated frontend and backend architecture may provide greater customization and scalability for a large public-facing application.

## 14. Scalability Considerations

### 14.1 Estimated Data Growth

Using a reference network size of 1,526 stations and an idealized collection frequency of once per minute:

| Period | Estimated observations |
|---|---:|
| One snapshot | 1,526 |
| One hour | 91,560 |
| One day | 2,197,440 |
| Seven days | 15,382,080 |
| Thirty days | 65,923,200 |
| 365 days | 802,065,600 |

These figures are theoretical workload estimates, not measured database row counts.

Actual ingestion volume depends on station availability, polling duration, interruptions and duplicate observations.

### 14.2 Potential Scaling Strategies

As the platform grows, potential improvements include:

- Time-based table partitioning.
- Automated data retention policies.
- Precomputed hourly aggregations.
- Database connection pooling.
- Separate analytical storage.
- Additional monitoring and alerting.
- Increased broker and database capacity.
- Independent service scaling.

These are architectural options rather than currently implemented features.

Any scaling decision should be based on measured query performance, ingestion throughput, storage growth and operational requirements.

## 15. Current Limitations and Future Improvements

| Area | Current limitation | Potential improvement |
|---|---|---|
| Publishing | No publisher confirmations | Confirm broker acceptance |
| Retries | No explicit bounded message retry mechanism | Configurable retry limits |
| Recovery | No exponential backoff | Increasing retry delays |
| Invalid messages | Rejected without dedicated failure storage | Dead-letter queue |
| Monitoring | Application logs and dashboard freshness | Centralized monitoring and alerting |
| Storage | Shared regular snapshots table | Partitioning and retention |
| Analytics | On-demand PostgreSQL aggregation | Precomputed or dedicated analytical storage |
| Security | Shared application database credentials in cloud Compose | Separate least-privilege accounts |
| Deployment | Single application VM | High-availability architecture if required |
| Data provenance | No dedicated source column | Explicit source tracking |
| Forecasting | Not implemented | Predictive station availability |

Future improvements should be introduced incrementally, tested independently and documented through Architecture Decision Records (ADRs).

## 16. Related Documentation

Current repository documentation:

- [Data Contract](DATA_CONTRACT.md)
- [Historical Dashboard](HISTORICAL_DASHBOARD.md)
- [Historical Ingestion Guide](../guide.md)
- [Team Workflow](TEAM_WORKFLOW.md)

Additional documentation planned for the documentation sprint:

- `DEPLOYMENT.md`
- `RUNBOOK.md`
- `STREAMING.md`
- `HISTORICAL_INGESTION.md`
- `DATA_QUALITY.md`
- `TESTING_AND_PERFORMANCE.md`
- `adr/`

Documentation links should be updated when the corresponding files are created or moved.

## 17. Conclusion

Paris Bike Flow demonstrates an integrated data engineering architecture that combines near-real-time streaming, historical batch ingestion, managed cloud storage and interactive analytics.

The architecture prioritizes simplicity, reproducibility and maintainability while incorporating transactional processing, duplicate prevention, asynchronous messaging and data freshness monitoring.

The current implementation provides a foundation for future improvements in reliability, scalability, security and analytical capabilities.

---

Project: Paris Bike Flow

Document: System Architecture

Version: 1.0

Status: Current MVP architecture

Reference implementation: Git commit 37dbe3e
