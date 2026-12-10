# 🚲 Paris Bike Flow

**Near-real-time and historical Vélib' bike availability analytics**

From live bike-sharing data to actionable insights through cloud-based data engineering.

![Python](https://img.shields.io/badge/Python-3.12-3776AB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%7C%2017-4169E1)
![RabbitMQ](https://img.shields.io/badge/RabbitMQ-3.13-FF6600)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)
![Google Cloud](https://img.shields.io/badge/Google%20Cloud-Platform-4285F4)
![Status](https://img.shields.io/badge/Status-MVP%20Implemented-success)

## 🎥 Project Demo

Watch the demonstration of Paris Bike Flow, our end-to-end Data Engineering capstone project developed during the Le Wagon bootcamp.

[![Paris Bike Flow – Project Demo](https://img.youtube.com/vi/pXrCY7GFp9Q/hqdefault.jpg)](https://www.youtube.com/watch?v=pXrCY7GFp9Q)

[▶ Watch the project demo on YouTube](https://www.youtube.com/watch?v=pXrCY7GFp9Q)



## 1. Project Overview

Paris Bike Flow is an end-to-end data engineering project that collects, processes, stores and visualizes bike-sharing availability across Paris.

The project combines near-real-time station observations with historical data to help users:

- Find available bicycles and parking spaces.
- Explore station availability through an interactive map.
- Compare mechanical and electric bicycle availability.
- Understand historical availability patterns.
- Evaluate the freshness of incoming data.
- Explore hourly historical trends.

The project was developed by a team of four Data Engineering bootcamp students.

## 2. Project Achievements

| Metric | Result |
|---|---|
| Station metadata records | 1,526 |
| Historical observations imported | Approximately 59 million |
| Historical Parquet files | 28 |
| Configured polling delay | 60 seconds |
| Cloud application services | 5 |
| Data ingestion pipelines | 2 |
| Dashboard views | Live map and History |
| Development team | 4 members |

The historical observation count represents the historical ingestion milestone, not the current database row count.

The polling delay is a configuration value. Actual collection intervals also include API request and message publication time.

## 3. Key Features

### Live Dashboard

- Interactive map of Paris bike-sharing stations.
- Near-real-time bicycle and parking-space availability.
- Mechanical and electric bicycle counts.
- Station search and filtering.
- Availability status indicators.
- Data freshness classification.
- Periodic dashboard refresh.

### Historical Dashboard

- Station-specific historical analysis.
- Hourly average, minimum and maximum bicycle availability.
- Mechanical and electric bicycle availability trends.
- Parking-space availability trends.
- Date-range selection.
- CSV (Comma-Separated Values) data export.

Historical availability observations describe station inventory over time. They do not directly measure completed rentals or individual journeys.

### Data Engineering

- Independent streaming and historical ingestion pipelines.
- Asynchronous messaging through RabbitMQ.
- Transactional PostgreSQL writes.
- Duplicate observation prevention through database constraints.
- Bulk historical ingestion.
- Indexed database queries.
- On-demand SQL (Structured Query Language) aggregations.
- Containerized cloud deployment.

## 4. Data Sources

### Live Vélib' Métropole Data

The live pipeline retrieves station availability through the Vélib' open data feed.

- Station status: bicycle and parking-space availability.
- Station information: names, coordinates and capacity.
- Data format: JSON (JavaScript Object Notation).

Source:

https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole/station_status.json

Station metadata:

https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole/station_information.json

### Historical Vélib' Dataset

Historical station observations are obtained from a publicly available Hugging Face dataset.

- Dataset: angelosaadeh/velib
- Format: Apache Parquet
- Processing: Python and Polars
- Destination: PostgreSQL

Source:

https://huggingface.co/datasets/angelosaadeh/velib

### Data Licensing and Attribution

The external datasets used in Paris Bike Flow are attributed as follows:

**Live data**

- Provider: Vélib' Métropole (Smovengo / Syndicat Autolib' et Vélib' Métropole).
- Source: [Official Vélib' Métropole Open Data](https://www.velib-metropole.fr/donnees-open-data-gbfs-du-service-velib-metropole).
- Licence: [Etalab Open Licence 2.0](https://www.etalab.gouv.fr/wp-content/uploads/2018/11/open-licence.pdf), confirmed by the official Vélib' Métropole Open Data documentation.
- Licence documentation accessed: 2026-11-29.
- Live collection timestamps are stored in `src_ts`.
- Original station-reported update timestamps are preserved in `last_reported`.
- For historical observations, `src_ts` represents the original API feed update time.

**Historical data**

- Dataset: Vélib' Métropole station status, every minute (unofficial).
- Author: [Angelo Saadeh](https://www.angelosaadeh.fr).
- Source: [Hugging Face Dataset](https://huggingface.co/datasets/angelosaadeh/velib).
- Licence: [Etalab Open Licence 2.0](https://www.etalab.gouv.fr/wp-content/uploads/2018/11/open-licence.pdf).
- Licence documentation accessed: 2026-11-29.
- Original data sources: Vélib' Métropole GBFS feeds and Base Adresse Nationale (BAN), with address enrichment through the IGN Géoplateforme geocoding service.
- Historical test fixture date: 2026-10-28.
- Test fixture integrity: verified on 2026-11-29 by comparing
  SHA-256 checksums against the original Hugging Face file.

**Data transformations**

Paris Bike Flow ingests, validates and stores station observations in PostgreSQL and produces hourly aggregations and analytical visualisations.

External datasets remain subject to their respective licences, independently of the project's software licence.

Paris Bike Flow is an independent educational project and is not affiliated with or endorsed by Vélib' Métropole, Smovengo or the historical dataset author.


## 5. System Architecture

The system separates live streaming from historical batch ingestion while using a shared PostgreSQL database.

```mermaid
flowchart LR
    subgraph Sources["Data Sources"]
        API["Vélib' Live API"]
        HF["Historical Parquet"]
    end

    subgraph Streaming["Live Streaming"]
        P["Python Producer"]
        Q["RabbitMQ"]
        C["Python Consumer"]
        API --> P --> Q --> C
    end

    subgraph Batch["Batch Ingestion"]
        I["Python and Polars"]
        HF --> I
    end

    subgraph Storage["Google Cloud SQL"]
        DB[("PostgreSQL")]
    end

    subgraph Visualization["Streamlit Dashboard"]
        L["Live Map"]
        H["Historical Analytics"]
    end

    C --> DB
    I --> DB
    DB --> L
    DB --> H
```

### Live Streaming Pipeline

1. The Python producer retrieves station availability.
2. A snapshot message is published to RabbitMQ.
3. The consumer validates and processes the message.
4. Observations are written to PostgreSQL.
5. Successfully committed messages are acknowledged.
6. The dashboard queries the latest available observations.

### Historical Batch Pipeline

1. Historical Parquet files are retrieved from Hugging Face.
2. Python and Polars process the historical observations.
3. Data is bulk-loaded into PostgreSQL.
4. Duplicate observations are prevented through a uniqueness constraint.
5. Historical analytics are calculated through SQL queries.

### Architectural Approach

The current Minimum Viable Product uses a unified PostgreSQL storage architecture.

BigQuery was considered as an analytical storage alternative but was not implemented in the final MVP.

Detailed architecture, implementation decisions and trade-offs:

- [System Architecture](docs/ARCHITECTURE.md)
- [Architecture Decision Records](docs/adr/README.md)

## 6. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Data ingestion and application development |
| Requests | Live API communication |
| RabbitMQ | Asynchronous message broker |
| Pika | Python RabbitMQ client |
| PostgreSQL | Unified live and historical data storage |
| Psycopg | Python PostgreSQL connectivity |
| Polars | Historical data processing |
| PyArrow | Apache Parquet support |
| Pandas | Dashboard data manipulation |
| Streamlit | Interactive web dashboard |
| PyDeck | Geospatial station visualization |
| Google Compute Engine | Cloud application hosting |
| Google Cloud SQL | Managed PostgreSQL database |
| Cloud SQL Auth Proxy | Secure database connectivity |
| Google Secret Manager | Credential retrieval for historical ingestion |
| Docker | Application containerization |
| Docker Compose | Multi-container orchestration |
| Pytest | Automated testing |
| Git and GitHub | Version control and collaboration |

## 7. Database Design

The current architecture uses two shared PostgreSQL tables.

### Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    STATIONS ||..o{ SNAPSHOTS : "logical association"

    STATIONS {
        BIGINT station_id PK
        TEXT station_code
        TEXT name
        DOUBLE latitude
        DOUBLE longitude
        INTEGER capacity
        INTEGER observed_capacity
    }

    SNAPSHOTS {
        BIGINT station_id
        BIGINT src_ts
        SMALLINT bikes
        SMALLINT docks
        SMALLINT mechanical
        SMALLINT ebike
        BIGINT last_reported
        SMALLINT is_installed
        SMALLINT is_renting
        SMALLINT is_returning
    }
```

### Stations

Stores station metadata, including names, geographical coordinates and capacity.

### Snapshots

Stores timestamped live and historical station observations.

### Database Integrity

- Station identifiers are unique in the stations table.
- Observation uniqueness is enforced through a composite unique index on station_id and src_ts.
- Duplicate observations are ignored during ingestion.
- Timestamps are stored as Unix seconds in Coordinated Universal Time (UTC).
- Indexed station and timestamp queries support dashboard access.
- Station coordinates and capacity have validation constraints.

The relationship between stations and snapshots is logical. The current snapshots table does not enforce a foreign key constraint.

### Historical Analytics

Historical aggregations are calculated on demand using SQL.

Supported measurements include:

- Average bicycle availability.
- Minimum and maximum bicycle availability.
- Average parking-space availability.
- Mechanical and electric bicycle availability.
- Observation and sample counts.

Missing observations are distinguished from recorded zero availability.

## 8. Interactive Dashboard

The Streamlit application provides two main views.

### 8.1 Live Map

The live dashboard displays the latest available station observations on an interactive map.

Station availability is represented through color-coded markers.

| Color | Meaning |
|---|---|
| Green | Five or more available bicycles |
| Orange | One to four available bicycles |
| Red | No available bicycles |
| Grey | Unavailable station or missing required status information |

### Data Freshness

The application evaluates the age of the collected observations.

| Status | Pipeline observation age |
|---|---|
| Fresh | 0–120 seconds |
| Delayed | More than 120 and up to 300 seconds |
| Stale | More than 300 seconds |
| Unknown | Missing or negative age |

Pipeline observation age and source reporting age are separate measurements.

### 8.2 Historical Dashboard

The historical dashboard enables users to explore station availability over time.

Features include:

- Station selection.
- Date-range selection.
- Hourly availability charts.
- Mechanical and electric bicycle comparison.
- Minimum, maximum and average availability.
- CSV export.

Historical queries support a maximum date range of 31 calendar days per request.

See [Historical Dashboard Documentation](docs/HISTORICAL_DASHBOARD.md).

Dashboard screenshots will be added during the documentation sprint.

## 9. Deployment Architecture

The reference cloud deployment runs application services on Google Compute Engine and stores data in Google Cloud SQL.

```mermaid
flowchart TD
    API["Vélib' Live API"]
    USER["User Browser"]

    subgraph VM["Google Compute Engine"]
        subgraph Compose["Docker Compose"]
            P["Producer"]
            Q["RabbitMQ"]
            C["Consumer"]
            D["Streamlit Dashboard"]
            X["Cloud SQL Auth Proxy"]

            P --> Q --> C
            C --> X
            D --> X
        end
    end

    DB[("Google Cloud SQL PostgreSQL")]

    API --> P
    X --> DB
    USER -->|SSH tunnel| D
```

The cloud deployment contains five containerized services:

| Service | Responsibility |
|---|---|
| producer | Collect and publish live station observations |
| rabbitmq | Buffer and deliver snapshot messages |
| consumer | Process messages and write observations |
| cloud-sql-proxy | Provide authenticated Cloud SQL connectivity |
| dashboard | Present live and historical analytics |

The managed PostgreSQL database runs outside the application containers.

The dashboard is accessed through an SSH (Secure Shell) tunnel rather than a publicly exposed Streamlit port.

## 10. Getting Started

### Prerequisites

Depending on the selected deployment mode:

- Git.
- Docker and Docker Compose.
- Python 3.12 for direct Python development.
- Google Cloud CLI for cloud deployment.
- Authorized cloud and database access.

### 10.1 Clone the Repository

```bash
git clone https://github.com/paris-bike-flow-team/paris-bike-flow.git
cd paris-bike-flow
```

Repository access is required if the repository is private.

### 10.2 Configure the Environment

For a new environment, create a local configuration file:

```bash
cp .env.example .env
```

Do not overwrite an existing working configuration.

Replace placeholder values with the appropriate local or authorized cloud configuration.

Never commit actual credentials.

### 10.3 Local Infrastructure

Validate the Docker Compose configuration:

```bash
docker compose --profile app config --quiet
```

Start local PostgreSQL and RabbitMQ:

```bash
docker compose up -d postgres rabbitmq
```

Inspect service status:

```bash
docker compose ps
```

Station metadata must be populated before the dashboard can display meaningful station information.

Follow the deployment guide for database initialization, metadata loading and application startup.

The legacy historical-loader Compose profile currently references an outdated entry point. Use the documented historical ingestion procedure instead.

### 10.4 Cloud Deployment

The cloud deployment configuration is maintained in:

docker-compose.cloud.yml

Validate the configuration:

```bash
docker compose -f docker-compose.cloud.yml config --quiet
```

Cloud deployment requires an authorized Google Cloud environment, Cloud SQL connectivity and valid database credentials.

Do not start or restart shared cloud services without coordinating with the team.

### 10.5 Local Dashboard Against Cloud SQL

Authorized developers can connect a local dashboard to the shared cloud database through a local Cloud SQL Auth Proxy configuration.

Use a read-only database account where available.

Do not start additional streaming producers or consumers against the shared database without coordination.

Complete instructions:

- [Deployment Guide](docs/DEPLOYMENT.md)
- [Operational Runbook](docs/RUNBOOK.md)

## 11. Repository Structure

```text
paris-bike-flow/
├── streaming/
│   ├── producer.py
│   └── consumer.py
├── database/
│   ├── schema.sql
│   ├── stations_schema.sql
│   ├── load_stations.py
│   └── hourly_snapshots.sql
├── dashboard/
│   ├── app.py
│   ├── db.py
│   ├── freshness.py
│   ├── live.py
│   ├── live_map.py
│   ├── live_preview.py
│   ├── live_queries.py
│   ├── history.py
│   └── history_queries.py
├── tests/
│   ├── test_consumer.py
│   ├── test_history.py
│   ├── test_hourly_snapshots.py
│   └── data_exploration/
├── docs/
│   ├── adr/
│   ├── ARCHITECTURE.md
│   ├── DATA_CONTRACT.md
│   ├── DEPLOYMENT.md
│   ├── HISTORICAL_DASHBOARD.md
│   ├── RUNBOOK.md
│   └── TEAM_WORKFLOW.md
├── ingest.py
├── guide.md
├── Dockerfile
├── docker-compose.yml
├── docker-compose.cloud.yml
├── requirements.txt
├── pyproject.toml
├── poetry.lock
├── .env.example
├── .dockerignore
├── .gitignore
└── README.md
```

This tree shows the main application and documentation files.

Additional component documentation will be introduced during the documentation sprint.

Local credentials, personal configuration overrides and generated files are intentionally excluded from this overview.

## 12. Reliability and Data Integrity

The current implementation includes several mechanisms to improve data reliability.

| Mechanism | Purpose |
|---|---|
| Durable RabbitMQ queue | Preserve queue definitions across broker restarts |
| Persistent messages | Support message persistence |
| Manual acknowledgments | Acknowledge successfully processed messages |
| Transactional database writes | Prevent partially committed snapshots |
| Composite unique index | Prevent duplicate station observations |
| Idempotent inserts | Support repeated processing without duplicate rows |
| Message rejection | Reject malformed messages |
| Message requeueing | Support recovery from handled database failures |
| Container restart policies | Support recovery from service interruptions |
| Data freshness indicators | Make outdated observations visible |

The consumer acknowledges successfully processed messages after the database transaction commits.

The implementation supports redelivery and idempotent database writes, but does not guarantee end-to-end exactly-once delivery.

Publisher confirmations, bounded retries, exponential backoff and a Dead-Letter Queue (DLQ) remain planned reliability improvements.

## 13. Testing and Validation

Automated tests are maintained in the tests directory.

| Test file | Focus |
|---|---|
| tests/test_consumer.py | Streaming consumer behavior |
| tests/test_history.py | Historical dashboard functionality |
| tests/test_hourly_snapshots.py | Hourly aggregation queries |

### Validation Areas

- Streaming message processing.
- Duplicate observation handling.
- Database integration.
- Historical SQL aggregations.
- Dashboard functionality.
- Data freshness.
- Docker Compose configuration.
- End-to-end pipeline integration.

### Running Tests

With the project dependencies and required test environment configured:

```bash
python -m pytest -v
```

Some tests require additional database configuration.

Do not run database integration tests against the shared cloud database without reviewing their behavior and coordinating with the team.

### Performance Evaluation

Performance evaluation should consider:

- Historical data volume.
- Database storage size.
- Live query execution time.
- Historical aggregation query execution time.
- Dashboard loading time.
- Streaming throughput.
- Observation freshness.
- Resource utilization.

Performance results must include the measurement environment and methodology.

Detailed testing procedures and verified performance measurements will be added during the documentation sprint.

## 14. Engineering Decisions and Trade-offs

The architecture was selected according to project requirements, development time, team capacity and operational complexity.

| Decision | Rationale |
|---|---|
| Separate streaming and batch pipelines | Independent processing responsibilities |
| RabbitMQ | Decouple live collection from database ingestion |
| Unified PostgreSQL storage | Simplify integration and dashboard access |
| Composite unique index | Prevent duplicate station observations |
| Regular indexed tables | Reduce initial database complexity |
| On-demand hourly aggregations | Avoid maintaining additional aggregation pipelines |
| Managed Cloud SQL | Reduce database administration responsibilities |
| Docker Compose | Reproducible multi-container deployment |
| Streamlit | Rapid delivery of an interactive Python dashboard |

Alternative technologies, including BigQuery, database partitioning and precomputed aggregations, were considered during architectural planning.

Technology selection was driven by project requirements rather than the number of technologies used.

See the [Architecture Decision Records](docs/adr/README.md) for detailed context, alternatives and implementation status.

## 15. Security

The project follows several security practices:

- Local credential files are intended to remain outside version control. Credential exclusions must be verified before committing changes.
- Environment variables provide application configuration.
- Cloud SQL Auth Proxy provides authenticated database connectivity.
- PostgreSQL authentication remains separate from Google Cloud authentication.
- Google Secret Manager supports credential retrieval for historical ingestion.
- The cloud dashboard port is bound to the virtual machine's loopback interface.
- Remote dashboard access uses SSH port forwarding.
- Read-only database accounts can support authorized analytics development.

The current deployment does not fully separate consumer and dashboard database credentials.

Further improvements include dedicated application identities, keyless authentication and more granular database permissions.

## 16. Known Limitations

The current MVP has several identified limitations.

| Area | Current limitation |
|---|---|
| Message publication | Publisher confirmations are not enabled |
| Failure recovery | No bounded retry policy or exponential backoff |
| Failed messages | No dedicated Dead-Letter Queue |
| Data retention | No implemented automatic retention policy |
| Data provenance | Live and historical observations share a table without explicit source identification |
| Database design | No enforced foreign key between snapshots and stations |
| Database scalability | Regular indexed tables without time-based partitioning |
| Historical analytics | Aggregations are calculated on demand |
| Database security | Application reader and writer credentials are not fully separated |
| Deployment | Application services run on a single virtual machine |
| Dashboard access | No dedicated public application authentication layer |
| Historical loader | Legacy local Compose entry point requires correction |
| Automated validation | No configured Continuous Integration pipeline |

These limitations are documented to support informed future development.

The MVP should not be interpreted as a fully production-ready platform.

## 17. Future Development Roadmap

Future development should prioritize reliability and maintainability before introducing unnecessary infrastructure complexity.

### Phase 1 — Reliability

- Introduce RabbitMQ publisher confirmations.
- Implement bounded retries.
- Introduce exponential backoff.
- Configure a Dead-Letter Queue.
- Expand failure recovery and message redelivery tests.
- Improve service readiness checks.

### Phase 2 — Security and Maintainability

- Separate database reader and writer credentials.
- Evaluate keyless cloud authentication.
- Correct the legacy historical loader configuration.
- Improve dependency reproducibility.
- Introduce Continuous Integration (CI).
- Improve operational monitoring and structured logging.

### Phase 3 — Data Lifecycle and Performance

- Define a safe data retention and archival strategy.
- Introduce explicit data provenance.
- Evaluate potentially redundant database indexes.
- Benchmark historical aggregation queries.
- Evaluate PostgreSQL partitioning.
- Evaluate precomputed hourly aggregations.

### Phase 4 — Analytics and Scalability

- Evaluate BigQuery for large analytical workloads.
- Explore station availability forecasting.
- Evaluate additional dashboard functionality.
- Explore notification and recommendation features.
- Evaluate horizontal scaling when justified by workload measurements.

The roadmap describes proposed improvements, not committed delivery dates or implemented functionality.

## 18. Team Contributions

Paris Bike Flow was developed collaboratively by four Data Engineering bootcamp students.

| Team member | Primary contribution |
|---|---|
| Member 1 | System architecture, cloud deployment, streaming producer, pipeline integration, live map and data freshness |
| Member 2 | Streaming consumer reliability, message handling, live dashboard, station search and filtering |
| Member 3 | Historical ingestion, database integration, data quality and secure database access |
| Member 4 | Historical SQL analytics, hourly aggregations, database connectivity and historical dashboard |

All members contribute to integration, testing, technical discussions, documentation and project delivery.

See [Team Collaboration and Engineering Workflow](docs/TEAM_WORKFLOW.md).

## 19. Documentation

### Architecture and Operations

| Document | Description |
|---|---|
| [System Architecture](docs/ARCHITECTURE.md) | Components, data flow and system design |
| [Architecture Decision Records](docs/adr/README.md) | Architectural decisions and trade-offs |
| [Deployment Guide](docs/DEPLOYMENT.md) | Environment setup and deployment procedures |
| [Operational Runbook](docs/RUNBOOK.md) | Troubleshooting and operational procedures |
| [Team Workflow](docs/TEAM_WORKFLOW.md) | Engineering and collaboration practices |

### Data and Analytics

| Document | Description |
|---|---|
| [Data Contract](docs/DATA_CONTRACT.md) | Shared data structures and interfaces |
| [Historical Ingestion Guide](guide.md) | Existing historical ingestion instructions |
| [Historical Dashboard](docs/HISTORICAL_DASHBOARD.md) | Historical analytics and dashboard implementation |

### Documentation in Progress

The documentation sprint will introduce or expand:

- Streaming pipeline documentation.
- Testing and performance reports.
- Historical ingestion documentation.
- Data quality documentation.
- Dashboard screenshots and supporting visuals.

The documentation index will be updated after the component Pull Requests are merged.

## 20. Project Status

**Minimum Viable Product implemented and demonstrated.**

Current focus:

- Completing professional technical documentation.
- Reviewing architecture and implementation decisions.
- Recording verified performance measurements.
- Preparing reliability and security improvements.

The project demonstrates the integration of streaming data ingestion, historical batch processing, relational database storage, cloud deployment and interactive analytics within a single end-to-end data engineering system.

---

**Paris Bike Flow — From live station observations to meaningful urban mobility insights.**

Developed as a collaborative Data Engineering bootcamp project.
