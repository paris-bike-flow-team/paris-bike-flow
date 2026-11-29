
# ADR-009: Cloud SQL and Compute Engine Deployment

## Metadata

- Decision status: Proposed retrospective record — pending team approval
- Implementation status: Implemented
- Implementation period: November 2026
- Decision owners: Paris Bike Flow team
- Related ADRs: ADR-001, ADR-002, ADR-007, ADR-008, ADR-010

## Context

Paris Bike Flow requires a shared cloud environment
for continuous data ingestion, historical storage
and interactive data visualization.

A purely local deployment would introduce several
limitations:

- Streaming depends on a developer's computer.
- Team members maintain separate environments.
- Database contents may differ between developers.
- Local hardware resources are limited.
- Continuous operation is difficult to maintain.
- Integration testing becomes more complicated.

The project requires a deployment architecture
that supports independent development, shared data,
continuous ingestion and reproducible execution.

The deployment must also remain manageable within
the project timeline and available cloud budget.

## Decision

Deploy the application using Google Cloud Platform
(GCP), with:

- Google Compute Engine for application hosting.
- Google Cloud SQL for managed PostgreSQL storage.
- Docker for application containerization.
- Docker Compose for service orchestration.
- RabbitMQ for asynchronous message delivery.
- Cloud SQL Auth Proxy for database connectivity.
- Streamlit for interactive data visualization.
- SSH tunneling for restricted dashboard access.

Run the application services on one Compute Engine
virtual machine.

Keep PostgreSQL outside the application VM
as a managed Cloud SQL database.

VM stands for Virtual Machine.

Do not introduce Kubernetes during the initial
Minimum Viable Product (MVP).

## Deployed Architecture

```mermaid
flowchart TB
    API["Smovengo API"]
    HF["Hugging Face Historical Parquet"]

    subgraph GCP["Google Cloud Platform"]

        subgraph VM["Compute Engine VM"]

            subgraph Docker["Docker Compose Network"]
                P["Producer"]
                R["RabbitMQ"]
                C["Consumer"]
                D["Streamlit Dashboard"]
                X["Cloud SQL Auth Proxy"]

                P --> R
                R --> C
                C --> X
                D --> X
            end

            V[("RabbitMQ Persistent Volume")]
            R --> V
        end

        DB[("Cloud SQL PostgreSQL")]
        X --> DB
    end

    API --> P
    HF --> H["Historical Batch Loader"]
    H --> DB

    U["Authorized User"]
    U --> S["SSH Tunnel"]
    S --> D
```

The historical batch loader is executed separately.

It is not one of the five continuously deployed
Docker Compose services.

Its database connection depends on the selected
historical ingestion environment.

## Alternatives Considered

### Alternative A — Local Deployment

Run the complete application on a developer's
computer using Docker Compose.

Advantages:

- Simple development environment.
- No continuous cloud compute costs.
- Fast local experimentation.
- Convenient debugging.

Disadvantages:

- Depends on local computer availability.
- Difficult continuous operation.
- Limited shared team access.
- Local hardware constraints.
- Less representative of cloud deployment.

Local deployment remains useful for development
and testing.

### Alternative B — Compute Engine with Cloud SQL

Run application containers on a cloud VM and
use managed PostgreSQL storage.

Advantages:

- Shared deployment environment.
- Independent operation from developer computers.
- Managed database infrastructure.
- Reproducible containerized services.
- Centralized application logs.
- Straightforward team access management.
- Lower orchestration complexity than Kubernetes.

Disadvantages:

- Continuous infrastructure costs.
- Single-VM failure risk.
- Manual application deployment.
- Limited automatic application scaling.
- VM maintenance remains necessary.

This is the selected MVP architecture.

### Alternative C — Self-Managed PostgreSQL on Compute Engine

Run PostgreSQL alongside the application containers
on the same virtual machine.

Advantages:

- Direct control over database configuration.
- Fewer separate cloud services.
- Potentially lower infrastructure costs for
  some small workloads.

Disadvantages:

- Database maintenance responsibility.
- Backup and recovery responsibility.
- Competition for VM resources.
- Greater impact from VM failure.
- More operational administration.

This alternative was not selected for the
cloud deployment.

### Alternative D — Kubernetes Deployment

Deploy application services using Kubernetes,
potentially through Google Kubernetes Engine (GKE).

Advantages:

- Declarative application deployment.
- Container scheduling.
- Automated workload reconciliation.
- Support for horizontal scaling.
- Rolling application updates.
- More advanced orchestration capabilities.

Disadvantages:

- Additional infrastructure complexity.
- Greater configuration requirements.
- Additional networking and security considerations.
- More demanding operational knowledge.
- Increased implementation and testing effort.

Kubernetes was deferred because the MVP does not
currently require its orchestration capabilities.

## Rationale

Compute Engine and Cloud SQL provide a practical
balance between infrastructure control and
managed cloud services.

The application consists of a small number of
independent services with clearly defined
responsibilities.

Docker Compose provides sufficient orchestration
for the current single-VM deployment.

Cloud SQL separates persistent application data
from the application compute environment.

This separation allows application containers
to be restarted or rebuilt without automatically
deleting the PostgreSQL database.

The architecture also allows future migration
toward more advanced deployment platforms.

## Cloud Infrastructure

| Component | Technology |
|---|---|
| Cloud provider | Google Cloud Platform |
| Application hosting | Compute Engine |
| Database service | Cloud SQL |
| Database engine | PostgreSQL |
| Reference PostgreSQL version | 16.15 |
| Container runtime | Docker |
| Service orchestration | Docker Compose |
| Message broker | RabbitMQ |
| Database connectivity | Cloud SQL Auth Proxy |
| Visualization | Streamlit |
| Restricted remote access | SSH tunneling |

The deployed infrastructure configuration
is documented in the deployment guide.

## Containerized Services

The cloud deployment is defined in:

docker-compose.cloud.yml

The configuration contains five services.

### 1. Cloud SQL Auth Proxy

Image:

    gcr.io/cloud-sql-connectors/cloud-sql-proxy:2.28.1

Responsibilities:

- Establish authorized Cloud SQL connectivity.
- Provide encrypted connectivity to Cloud SQL.
- Expose a PostgreSQL-compatible connection
  endpoint inside the Docker network.

Internal port:

    5432

The proxy listens on 0.0.0.0 inside its container.

The cloud Compose configuration does not publish
the proxy port directly to the VM host.

The instance connection name is supplied through
an environment variable.

### 2. RabbitMQ

Image:

    rabbitmq:3.13-management

Responsibilities:

- Receive station snapshot messages.
- Buffer messages between producer and consumer.
- Support asynchronous processing.
- Support message acknowledgments and redelivery.

Internal AMQP port:

    5672

AMQP stands for Advanced Message Queuing Protocol.

Management interface:

    127.0.0.1:15672

Persistent Docker volume:

    rabbitmq_cloud_data

The service includes a RabbitMQ health check.

The producer and consumer wait for RabbitMQ
to become healthy before starting.

### 3. Producer

Image:

    paris-bike-flow:cloud

Startup command:

```bash
python -m streaming.producer
```

Responsibilities:

- Retrieve live station availability.
- Construct snapshot messages.
- Publish messages to RabbitMQ.

The default configured polling interval is
60 seconds.

The actual time between observations may also
include request and processing time.

### 4. Consumer

Image:

    paris-bike-flow:cloud

Startup command:

```bash
python -m streaming.consumer
```

Responsibilities:

- Consume RabbitMQ snapshot messages.
- Validate and transform observations.
- Insert observations into PostgreSQL.
- Prevent duplicate observation keys.
- Acknowledge successfully processed messages.

The consumer connects to Cloud SQL through
the Cloud SQL Auth Proxy service.

### 5. Dashboard

Image:

    paris-bike-flow:cloud

Startup command:

```bash
python -m streamlit run dashboard/app.py \
    --server.address=0.0.0.0 \
    --server.port=8501
```

Responsibilities:

- Display live station availability.
- Display data freshness information.
- Provide station search and filtering.
- Display historical hourly analytics.

The dashboard connects to the same PostgreSQL
database through Cloud SQL Auth Proxy.

Host port binding:

    127.0.0.1:8501

The dashboard is not directly published on
all VM network interfaces.

## Shared Application Image

The producer, consumer and dashboard use
the same application image:

    paris-bike-flow:cloud

The image is built using the repository Dockerfile.

The Dockerfile defines:

- Python 3.12 slim base image.
- Shared Python dependencies.
- Application working directory /app.
- Unbuffered Python logging.
- Non-root application user.
- Application source code.

Docker Compose provides different startup
commands for each service.

This reduces environment differences between
application components.

However, sharing an image does not mean that
the services share the same running process.

Each service runs in its own container.

The image dependencies are not fully pinned
in the current requirements file, so exact
build reproducibility remains a future improvement.

## Service Communication

```mermaid
flowchart LR
    P["Producer"] -->|"rabbitmq:5672"| R["RabbitMQ"]
    R -->|"AMQP messages"| C["Consumer"]
    C -->|"cloud-sql-proxy:5432"| X["Cloud SQL Auth Proxy"]
    D["Dashboard"] -->|"cloud-sql-proxy:5432"| X
    X -->|"Encrypted connection"| DB[("Cloud SQL")]
```

Docker Compose provides internal service
name resolution.

Application containers communicate using
service names rather than fixed container
IP addresses.

For example:

    rabbitmq
    cloud-sql-proxy

IP stands for Internet Protocol.

The application does not require RabbitMQ's
AMQP port or the proxy's PostgreSQL port
to be publicly exposed.

## Database Connectivity and Authentication

Cloud SQL connectivity involves two distinct
authorization layers.

### Google Cloud Authorization

IAM stands for Identity and Access Management.

The identity used by Cloud SQL Auth Proxy
requires appropriate Google Cloud permissions.

A typical permission configuration uses:

    roles/cloudsql.client

The proxy also requires valid Google Cloud
credentials and network connectivity.

Application Default Credentials (ADC) provide
a standard mechanism for discovering Google
Cloud credentials.

On Compute Engine, a suitably configured
attached service account can provide credentials.

The cloud Compose file does not explicitly
mount a service account key or specify a
credential file.

The actual runtime identity and its permissions
must be verified in the deployed environment.

### PostgreSQL Authentication

The application also requires valid PostgreSQL
database credentials.

Cloud SQL Auth Proxy does not automatically
grant access to database tables.

PostgreSQL permissions determine whether a
database user can:

- Connect to the database.
- Read tables.
- Insert observations.
- Update records.
- Delete records.
- Modify the database schema.

Google Cloud IAM authorization and PostgreSQL
database authorization are separate concerns.

## Environment Configuration

The project uses environment variables for
deployment configuration.

Relevant variables include:

```dotenv
POSTGRES_TARGET=cloud

CLOUD_SQL_INSTANCE_CONNECTION_NAME=your-project:your-region:your-instance

CLOUD_POSTGRES_DB=velib
CLOUD_POSTGRES_USER=your_database_user
CLOUD_POSTGRES_PASSWORD=change_me

RABBITMQ_USER=your_rabbitmq_user
RABBITMQ_PASSWORD=change_me

STREAMING_INTERVAL_SECONDS=60
```

The values above are placeholders.

Real credentials must not be committed to
the Git repository.

The cloud Compose configuration explicitly
sets the internal database connection endpoint:

    CLOUD_POSTGRES_HOST=cloud-sql-proxy
    CLOUD_POSTGRES_PORT=5432

A locally running Cloud SQL Auth Proxy may
use a different endpoint, for example:

    127.0.0.1:5433

The local proxy endpoint and container
network endpoint must not be confused.

The .env.example file provides configuration
examples without containing production secrets.

## Security Boundaries

The deployment uses several security controls:

- Non-root application containers.
- Google Cloud identity-based authorization.
- PostgreSQL database authentication.
- Restricted host port bindings.
- Internal Docker networking.
- Encrypted Cloud SQL proxy connectivity.
- Environment-based credential configuration.
- SSH-based remote access.

These controls reduce unnecessary exposure.

They do not constitute a complete production
security architecture.

Environment variables can be inspected by
users with sufficient host or Docker access.

The cloud Compose configuration does not
demonstrate automated Secret Manager injection
for all continuously running services.

The historical ingestion workflow has its own
credential handling and should be documented
separately.

## Least-Privilege Access

The principle of least privilege requires
each identity to receive only the permissions
necessary for its responsibilities.

Recommended database permission separation:

| Role | Required responsibilities |
|---|---|
| Streaming consumer | Insert observations |
| Dashboard reader | Read required tables |
| Historical loader | Bulk ingestion and required staging operations |
| Database administrator | Schema and access management |
| Analyst | Read approved datasets |

These are recommended role boundaries.

The current cloud Compose configuration supplies
the same database username and password variables
to the consumer and dashboard.

Consequently, complete service-specific database
credential separation is not yet implemented
in this configuration.

Individual read-only team database accounts
can still be managed separately.

## SSH Tunneling

SSH stands for Secure Shell.

The dashboard is bound to the VM loopback
interface:

    127.0.0.1:8501

An authorized user can access the dashboard
through SSH local port forwarding.

```mermaid
flowchart LR
    B["Local Browser"]
    L["Local Port 8501"]
    T["Encrypted SSH Tunnel"]
    V["VM Loopback Port 8501"]
    D["Streamlit Container"]

    B --> L
    L --> T
    T --> V
    V --> D
```

Example command:

```bash
gcloud compute ssh paris-bike-flow-vm \
    --project=YOUR_PROJECT_ID \
    --zone=YOUR_VM_ZONE \
    -- -N -L 8501:127.0.0.1:8501
```

Open the dashboard locally at:

    http://localhost:8501

The project identifier and VM zone must be
replaced with the actual deployment values.

The SSH tunnel must remain active while
the dashboard is being accessed.

This approach avoids directly exposing
the Streamlit application to the public internet.

The RabbitMQ management interface can also
be accessed through authorized SSH forwarding.

## Persistence

### PostgreSQL Persistence

PostgreSQL data is stored in Cloud SQL,
outside the application containers.

Stopping or rebuilding the application
containers does not automatically delete
the Cloud SQL database.

Database backup and recovery settings must
be verified independently.

### RabbitMQ Persistence

RabbitMQ uses a named Docker volume:

    rabbitmq_cloud_data

This volume preserves broker data across
normal container recreation.

Durable queues and persistent messages
support message recovery under appropriate
broker conditions.

The volume remains dependent on the
underlying VM storage.

It does not provide cross-VM replication
or guaranteed disaster recovery.

## Startup Dependencies

The producer and consumer depend on a
healthy RabbitMQ service.

The consumer and dashboard depend on
the Cloud SQL Auth Proxy service starting.

There is an important distinction between:

- A container being started.
- A service being healthy.
- A database being ready to accept queries.

The current Compose configuration includes
a RabbitMQ health check.

It does not include a dedicated Cloud SQL
database readiness health check.

A started proxy container does not guarantee
that the database is immediately reachable.

Database connection failure handling remains
an important application responsibility.

## Restart Policies

All five cloud services use:

```yaml
restart: unless-stopped
```

This allows Docker to restart containers
after unexpected process termination,
subject to Docker restart policy behavior.

It can also restore previously running
services after a Docker daemon restart.

However, restart policies do not provide:

- Cross-VM failover.
- Automatic database recovery.
- Guaranteed message delivery.
- Automatic horizontal scaling.
- Detection of every application-level failure.
- Guaranteed recovery from configuration errors.

Restart policies improve basic operational
resilience but are not a substitute for
application-level reliability.

## Failure Scenarios

| Failure | Expected architectural impact |
|---|---|
| Producer stops | No new live snapshots are collected |
| Consumer stops | Messages may accumulate in RabbitMQ |
| Dashboard stops | Visualization becomes unavailable |
| RabbitMQ stops | Producer-consumer communication is interrupted |
| Cloud SQL proxy stops | Application database connectivity is interrupted |
| Cloud SQL becomes unavailable | Database reads and writes are interrupted |
| VM becomes unavailable | All five application services are affected |
| SSH tunnel closes | Remote dashboard access is interrupted |

The exact recovery behavior depends on
application error handling, service configuration
and infrastructure availability.

The deployment does not currently implement
application-level high availability.

## Docker Compose Versus Kubernetes

| Capability | Docker Compose | Kubernetes |
|---|---|---|
| Container orchestration | Single-host oriented | Cluster oriented |
| Service configuration | Compose YAML | Kubernetes resources |
| Restart management | Container restart policies | Workload reconciliation |
| Horizontal scaling | Primarily manual | Supports automated scaling |
| Multi-node scheduling | Not provided | Supported |
| Rolling deployments | Limited native capabilities | Supported |
| Operational complexity | Lower | Higher |

YAML is a human-readable data serialization
format commonly used for configuration.

Docker Compose is sufficient for the current
small collection of application services.

Kubernetes may become appropriate when
the project requires multi-node deployment,
independent service scaling or more advanced
application availability guarantees.

Kubernetes would not automatically resolve
database bottlenecks or application-level
message processing problems.

## Positive Consequences

- Shared cloud deployment environment.
- Continuous operation independent of local computers.
- Consistent application container environment.
- Managed PostgreSQL infrastructure.
- Separation of application compute and database storage.
- Restricted dashboard network exposure.
- Centralized container logs.
- Persistent RabbitMQ storage.
- Simplified application service management.
- Reduced initial orchestration complexity.

## Negative Consequences

- Single-VM dependency.
- No automatic application failover across VMs.
- Shared VM compute and memory resources.
- Continuous cloud infrastructure costs.
- Manual deployment and update procedures.
- No automated horizontal scaling.
- Incomplete service-specific credential separation.
- No dedicated database readiness health check.
- Limited application monitoring and alerting.
- No fully automated deployment pipeline.

## Cost Considerations

The cloud architecture introduces costs for:

- Compute Engine VM resources.
- Persistent VM disks.
- Cloud SQL compute resources.
- Cloud SQL storage.
- Database backups where applicable.
- Network traffic where applicable.
- Additional cloud services where used.

Stopping application containers does not
automatically stop Cloud SQL billing.

Stopping a VM does not necessarily eliminate
all associated infrastructure costs.

Persistent disks and other allocated resources
may continue generating charges.

The team should monitor actual cloud resource
usage and billing.

No quantitative cost comparison is claimed
without reviewing the deployed resource
configuration and billing measurements.

## Validation

The deployment should be validated using
non-destructive operational checks.

### Validate Compose Configuration

```bash
docker compose \
    -f docker-compose.cloud.yml \
    config --quiet
```

This validates the resolved Compose configuration.

It does not prove that cloud credentials,
network connectivity or database permissions
are correct.

### Inspect Running Services

```bash
docker compose \
    -f docker-compose.cloud.yml \
    ps
```

Expected services:

- cloud-sql-proxy
- rabbitmq
- producer
- consumer
- dashboard

### Inspect Streaming Logs

```bash
docker compose \
    -f docker-compose.cloud.yml \
    logs --tail=50 producer consumer
```

Review the logs for:

- Successful API retrieval.
- Snapshot publication.
- Message consumption.
- Database insertion.
- Connection errors.
- Unexpected process termination.

### Inspect RabbitMQ Queue

```bash
docker compose \
    -f docker-compose.cloud.yml \
    exec rabbitmq \
    rabbitmqctl list_queues \
    name messages_ready messages_unacknowledged consumers
```

This command inspects queue state.

It does not remove messages.

### Inspect Container Resource Usage

```bash
docker stats --no-stream
```

Review:

- CPU utilization.
- Memory consumption.
- Network input and output.
- Block input and output.

CPU stands for Central Processing Unit.

### Validate Dashboard Connectivity

Run on the deployment VM:

```bash
curl -fsS \
    http://127.0.0.1:8501/_stcore/health
```

A successful health response confirms that
the Streamlit health endpoint is reachable.

It does not validate every dashboard query
or visualization.

### Validate Database Access

Using an authorized PostgreSQL connection:

```sql
SELECT current_user, current_database();
```

Verify that the connected database and
database role match the intended configuration.

The validation commands above are diagnostic
examples, not newly executed test results.

## Future Considerations

Potential improvements include:

### Security

- Separate consumer and dashboard database roles.
- Automated secret injection.
- Dedicated service identities.
- Credential rotation.
- Periodic access reviews.

### Reliability

- Database readiness checks.
- Publisher confirmations.
- Bounded message retries.
- Exponential backoff.
- Dead-letter queues.
- Automated failure recovery tests.

### Observability

- Centralized application metrics.
- Queue backlog monitoring.
- Database performance monitoring.
- Data freshness alerts.
- Structured application logging.
- Cloud cost alerts.

### Deployment Automation

- Automated tests.
- Automated container image builds.
- Container image versioning.
- Dependency version pinning.
- Continuous Integration and Continuous Delivery
  (CI/CD).
- Documented deployment rollback procedures.

### Scalability

- Independent application service scaling.
- Separate analytical infrastructure.
- Managed message broker alternatives.
- PostgreSQL read replicas where appropriate.
- Kubernetes or other managed deployment platforms.
- Multi-instance application deployment.

These improvements are not part of the
implemented MVP unless separately documented
and validated.

## Architectural Principle

Use managed cloud services where they reduce
operational complexity.

Use container orchestration appropriate to
the current application size and requirements.

Introduce additional infrastructure only
when reliability, security, scalability or
operational measurements justify it.

## References

- [System Architecture](../ARCHITECTURE.md)
- [Deployment Guide](../DEPLOYMENT.md)
- [Operational Runbook](../RUNBOOK.md)
- [ADR-001: Separate Streaming and Batch](001-separate-streaming-and-batch.md)
- [ADR-002: RabbitMQ Delivery Semantics](002-rabbitmq-delivery-semantics.md)
- [ADR-008: Unified PostgreSQL Storage](008-unified-postgresql-storage.md)
- [ADR-010: Streamlit Visualization](010-streamlit-visualization.md)
- Cloud SQL documentation: https://cloud.google.com/sql/docs/postgres
- Compute Engine documentation: https://cloud.google.com/compute/docs
- Docker Compose documentation: https://docs.docker.com/compose/
- Kubernetes documentation: https://kubernetes.io/docs/

---

Reference implementation: Git commit 37dbe3e

Documentation note: This ADR retrospectively records
the implemented cloud deployment architecture.

The formal ADR approval remains subject to team review.

Alternative comparisons, security recommendations
and future improvements are retrospective engineering
explanations.

Runtime IAM configuration, database backup settings
and infrastructure availability guarantees require
separate verification.

No infrastructure or application configuration
changes are included in this documentation update.
