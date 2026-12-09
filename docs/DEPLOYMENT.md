
# Paris Bike Flow — Deployment Guide

## 1. Overview

This document describes how to configure, deploy, operate and safely stop the Paris Bike Flow platform.

The project supports two deployment environments:

- Local development using Docker Compose and PostgreSQL.
- Cloud deployment using Google Compute Engine and Google Cloud SQL.

Both environments use the same application source code and shared Python Docker image.

### 1.1 Deployment Comparison

| Component | Local | Cloud |
|---|---|---|
| Application hosting | Developer workstation | Google Compute Engine |
| PostgreSQL | Docker container, version 17 | Cloud SQL, version 16 in the reference deployment |
| RabbitMQ | Docker container | Docker container |
| Application image | paris-bike-flow:dev | paris-bike-flow:cloud |
| Database connectivity | Direct | Cloud SQL Auth Proxy |
| Dashboard access | Local browser | SSH tunnel |
| Compose configuration | docker-compose.yml | docker-compose.cloud.yml |
| Persistent storage | Docker volumes | Cloud SQL and RabbitMQ Docker volume |
| Python version | 3.12 | 3.12 |

SSH stands for Secure Shell.

The system architecture is described in [ARCHITECTURE.md](ARCHITECTURE.md).

## 2. Prerequisites

### 2.1 Local Development

Install the following tools:

- Git.
- Docker Desktop or Docker Engine.
- Docker Compose v2.
- Python 3.12 for development outside containers.
- PostgreSQL client tools for direct database inspection.
- A code editor, such as Visual Studio Code.

Verify the installation:

```bash
git --version
docker --version
docker compose version
python3 --version
psql --version
```

Verify that Docker is running:

```bash
docker info
```

Python and PostgreSQL client tools are not required on the host for every container-based operation.

### 2.2 Cloud Deployment

Cloud deployment additionally requires:

- Google Cloud account.
- Access to the project repository.
- Google Cloud CLI (Command-Line Interface).
- Access to an authorized Google Cloud project.
- An existing Compute Engine virtual machine.
- An existing Cloud SQL PostgreSQL instance.
- Appropriate cloud and database permissions.
- Docker and Docker Compose installed on the virtual machine.

Verify the Google Cloud CLI installation:

```bash
gcloud version
```

## 3. Repository Setup

Clone the repository:

```bash
git clone https://github.com/paris-bike-flow-team/paris-bike-flow.git
cd paris-bike-flow
```

Switch to the main branch:

```bash
git switch main
git pull --ff-only origin main
```

Verify the current repository state:

```bash
git status -sb
git log -1 --oneline
```

All subsequent project commands should be executed from the repository root unless stated otherwise.

## 4. Environment Configuration

### 4.1 Create the Environment File

The repository provides `.env.example` as a configuration template.

If `.env` does not already exist, create it:

```bash
cp .env.example .env
chmod 600 .env
```

Do not overwrite an existing environment file containing valid configuration.

Open the file in your editor and replace placeholder values with the appropriate environment-specific settings.

The `.env` file must not be committed to Git.

Verify that Git ignores the file:

```bash
git check-ignore .env
```

### 4.2 Database Target

The application supports two database targets:

```dotenv
POSTGRES_TARGET=local
```

or:

```dotenv
POSTGRES_TARGET=cloud
```

The selected target determines which database configuration variables are used by the database connection modules.

Docker Compose also supplies service-specific environment variables.

### 4.3 Local PostgreSQL Configuration

Example:

```dotenv
POSTGRES_TARGET=local

POSTGRES_DB=paris_bike_flow
POSTGRES_USER=paris_bike
POSTGRES_PASSWORD=replace_with_secure_password
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
```

The hostname `localhost` is appropriate for host-side connections.

Inside the Docker Compose network, application services use the PostgreSQL service hostname:

`postgres`

### 4.4 Cloud PostgreSQL Configuration

Example:

```dotenv
POSTGRES_TARGET=cloud

CLOUD_POSTGRES_HOST=127.0.0.1
CLOUD_POSTGRES_PORT=5433
CLOUD_POSTGRES_DB=velib
CLOUD_POSTGRES_USER=your_database_user
CLOUD_POSTGRES_PASSWORD=replace_with_secure_password

CLOUD_SQL_INSTANCE_CONNECTION_NAME=your-project:your-region:your-instance
```

The host and port shown above are intended for a separately running host-side Cloud SQL Auth Proxy.

The cloud Docker Compose configuration overrides these values inside the application containers:

```dotenv
CLOUD_POSTGRES_HOST=cloud-sql-proxy
CLOUD_POSTGRES_PORT=5432
```

This allows containers to communicate through the internal Docker network.

### 4.5 RabbitMQ Configuration

Example:

```dotenv
RABBITMQ_HOST=localhost
RABBITMQ_PORT=5672
RABBITMQ_USER=paris_bike
RABBITMQ_PASSWORD=replace_with_secure_password
```

Use a dedicated RabbitMQ account rather than relying on the default guest account.

The Docker Compose services use the internal hostname:

`rabbitmq`

### 4.6 Streaming Configuration

```dotenv
STREAMING_INTERVAL_SECONDS=60
```

This controls the delay between producer polling iterations.

The actual time between snapshots also includes API request and publishing duration.

API stands for Application Programming Interface.

### 4.7 Environment Variable Reference

| Variable | Purpose |
|---|---|
| POSTGRES_TARGET | Select local or cloud database configuration |
| POSTGRES_DB | Local database name |
| POSTGRES_USER | Local database user |
| POSTGRES_PASSWORD | Local database password |
| POSTGRES_HOST | Local database hostname |
| POSTGRES_PORT | Local database port |
| CLOUD_POSTGRES_HOST | Cloud database proxy hostname |
| CLOUD_POSTGRES_PORT | Cloud database proxy port |
| CLOUD_POSTGRES_DB | Cloud database name |
| CLOUD_POSTGRES_USER | Cloud database user |
| CLOUD_POSTGRES_PASSWORD | Cloud database password |
| CLOUD_SQL_INSTANCE_CONNECTION_NAME | Cloud SQL instance connection identifier |
| RABBITMQ_HOST | RabbitMQ hostname |
| RABBITMQ_PORT | RabbitMQ messaging port |
| RABBITMQ_USER | RabbitMQ username |
| RABBITMQ_PASSWORD | RabbitMQ password |
| STREAMING_INTERVAL_SECONDS | Producer polling delay |

Never include actual passwords, private keys or access tokens in documentation.

## 5. Local Deployment

### 5.1 Local Architecture

```mermaid
flowchart LR
    API["Velib API"] --> P["Producer"]
    P --> MQ["RabbitMQ"]
    MQ --> C["Consumer"]
    C --> DB[("PostgreSQL 17")]
    DB --> D["Streamlit"]
    D --> B["Local Browser"]
```

The local Docker Compose configuration defines:

- PostgreSQL.
- RabbitMQ.
- Producer.
- Consumer.
- Dashboard.
- Historical loader placeholder.

The producer, consumer and dashboard belong to the `app` profile.

The historical loader belongs to the `historical` profile, but its configured entry point is not implemented.

Do not activate the historical profile in the current repository version.

### 5.2 Validate Configuration

```bash
docker compose --profile app config --quiet
```

The quiet option validates the configuration without printing resolved credentials.

### 5.3 Start Infrastructure

```bash
docker compose up -d postgres rabbitmq
```

Check service status:

```bash
docker compose ps
```

Wait until PostgreSQL and RabbitMQ report healthy status.

### 5.4 Verify PostgreSQL

```bash
docker compose exec postgres sh -c \
  'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

Open the PostgreSQL command-line client:

```bash
docker compose exec postgres sh -c \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

List database tables:

```sql
\dt public.*
```

Expected tables:

- public.snapshots
- public.stations

Exit PostgreSQL:

```sql
\q
```

### 5.5 Database Initialization

The local PostgreSQL service mounts:

- `database/schema.sql`
- `database/stations_schema.sql`

These scripts are executed automatically when PostgreSQL initializes an empty data directory.

They are not automatically executed again when an existing PostgreSQL volume is reused.

If an existing database requires schema updates, inspect the current schema and apply reviewed SQL scripts explicitly.

Do not delete the database volume merely to rerun initialization scripts.

### 5.6 Build the Application Image

```bash
docker compose --profile app build producer
```

The shared application image uses:

- Python 3.12 slim base image.
- Dependencies from requirements.txt.
- A non-root application user.
- Unbuffered Python logging.

The consumer and dashboard reuse the image built for the producer.

### 5.7 Load Station Metadata

Station metadata is loaded using:

`database/load_stations.py`

The loader reads the repository CSV file:

`tests/data_exploration/data/stations.csv`

CSV stands for Comma-Separated Values.

The loader inserts station records and updates existing station metadata when the same station identifier is encountered.

The current Docker build excludes the tests directory, so the station metadata loader should be executed from the repository checkout on the host.

Create a Python virtual environment if necessary:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Ensure that `.env` selects the local database and that the local PostgreSQL port is available.

Run:

```bash
python -m database.load_stations
```

Verify the station count:

```bash
docker compose exec postgres sh -c \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -c "SELECT COUNT(*) FROM public.stations;"'
```

The reference project dataset contains approximately 1,526 stations.

The exact count depends on the metadata dataset being loaded.

### 5.8 Start Application Services

```bash
docker compose --profile app up -d producer consumer dashboard
```

Verify the services:

```bash
docker compose --profile app ps
```

Inspect the streaming logs:

```bash
docker compose logs --tail=30 producer consumer
```

Follow logs continuously:

```bash
docker compose logs -f producer consumer
```

Press Ctrl+C to stop following logs.

This does not stop the running containers.

### 5.9 Open the Local Dashboard

Open the following address in a browser:

http://localhost:8501

The dashboard provides live station availability and historical analytics.

A newly initialized local database will not contain the complete historical dataset.

Historical charts will only display observations available in that database.

### 5.10 RabbitMQ Management Interface

Open:

http://localhost:15672

Authenticate using the configured RabbitMQ account.

The management interface can be used to inspect:

- Queue depth.
- Ready messages.
- Unacknowledged messages.
- Consumer connections.
- Message publishing and delivery rates.

The streaming queue is named:

`velib_snapshots`

## 6. Google Cloud Infrastructure

### 6.1 Cloud Architecture

```mermaid
flowchart TB
    U["Developer Browser"]
    API["Velib API"]

    subgraph GCP["Google Cloud Platform"]
        subgraph VM["Compute Engine VM"]
            P["Producer"]
            MQ["RabbitMQ"]
            C["Consumer"]
            D["Dashboard"]
            PX["Cloud SQL Auth Proxy"]
        end

        DB[("Cloud SQL PostgreSQL")]
    end

    API --> P
    P --> MQ
    MQ --> C
    C --> PX
    D --> PX
    PX --> DB
    U -->|"SSH Tunnel"| D
```

VM stands for Virtual Machine.

The reference deployment hosts the application containers on a Compute Engine VM.

PostgreSQL is hosted independently using Google Cloud SQL.

### 6.2 Reference Deployment Resources

| Resource | Reference value |
|---|---|
| Google Cloud project | YOUR_PROJECT_ID |
| Compute Engine VM | paris-bike-flow-vm |
| Cloud SQL instance | velib-db |
| Database name | velib |
| Database engine | PostgreSQL |
| Dashboard port | 8501 |
| RabbitMQ messaging port | 5672 |
| RabbitMQ management port | 15672 |
| Containerized Cloud SQL Proxy port | 5432 |
| Host-side proxy port convention | 5433 |

These identifiers describe the reference team deployment.

Developers deploying into another Google Cloud project must substitute their own resource identifiers.

The VM zone and Cloud SQL region should be discovered from the actual environment rather than assumed.

### 6.3 Authenticate with Google Cloud

```bash
gcloud auth login
```

Check the active account:

```bash
gcloud auth list
```

Set the appropriate project:

```bash
gcloud config set project YOUR_PROJECT_ID
```

Verify the configuration:

```bash
gcloud config get-value project
```

List available virtual machines:

```bash
gcloud compute instances list
```

List Cloud SQL instances:

```bash
gcloud sql instances list
```

Retrieve the Cloud SQL instance connection name:

```bash
gcloud sql instances describe YOUR_SQL_INSTANCE \
  --format="value(connectionName)"
```

Use the returned connection name in:

`CLOUD_SQL_INSTANCE_CONNECTION_NAME`

### 6.4 Required Permissions

IAM stands for Identity and Access Management.

Cloud permissions should follow the principle of least privilege.

| Permission or role | Purpose |
|---|---|
| Compute Engine access | Discover and access the VM |
| Appropriate SSH or OS Login permissions | Connect to the VM |
| Cloud SQL Client | Establish authorized Cloud SQL connections |
| Secret Manager Secret Accessor | Retrieve authorized ingestion secrets |
| PostgreSQL database privileges | Read or write database objects |

OS Login is Google Cloud's operating-system access management mechanism.

Cloud SQL Client does not automatically grant PostgreSQL table access.

Database authentication and database object privileges must be configured separately.

Avoid granting broad project Owner or Editor permissions when narrower permissions are sufficient.

### 6.5 Application Default Credentials

ADC stands for Application Default Credentials.

ADC allows Google Cloud client libraries to discover credentials through supported authentication mechanisms.

For local development requiring Google Cloud client libraries:

```bash
gcloud auth application-default login
```

This is separate from:

```bash
gcloud auth login
```

The first configures credentials for applications.

The second authenticates the Google Cloud CLI.

For applications running on Compute Engine, an appropriately configured attached service account is preferred over downloading long-lived service account keys.

The Cloud SQL Auth Proxy container must be able to discover valid Google Cloud credentials.

The attached VM service account must have appropriate IAM permissions and access scopes.

The cloud Compose file does not explicitly mount a local ADC credential file into the proxy container.

Consequently, authenticating on a workstation does not automatically authenticate the proxy container running on the VM.

### 6.6 Local Cloud SQL Access Using a Compose Override

Developers may run the cloud application containers on their local
machines while connecting to the shared Google Cloud SQL database.

This approach is useful for integration testing and dashboard
development without deploying application changes to the cloud VM.

#### Configuration Files

The local cloud setup combines two Docker Compose files:

| File | Responsibility |
|---|---|
| `docker-compose.cloud.yml` | Shared cloud application configuration |
| `docker-compose.cloud.local.yml` | Local authentication override |

The override extends the Cloud SQL Auth Proxy service with a
locally available service account credential file.

Example override:

```yaml
services:
  cloud-sql-proxy:
    environment:
      GOOGLE_APPLICATION_CREDENTIALS: /credentials/service-account.json
    volumes:
      - ${HOME}/.config/paris-bike-flow/service-account.json:/credentials/service-account.json:ro
```

The service account credential file must already exist on the host
machine and must belong to an authorized Google Cloud service account.

The `:ro` mount option makes the credential file read-only inside
the container.

Google Cloud authentication authorizes the proxy connection.
PostgreSQL credentials are still required for database access.

#### Version Control

The local override is not part of the shared repository.

Exclude it locally using `.git/info/exclude`:

```gitignore
docker-compose.cloud.local.yml
```

This exclusion applies only to the individual repository clone.
Each developer must configure their own exclusion.

Never commit service account JSON keys, database passwords or
other authentication credentials to Git.

#### Validate the Combined Configuration

```bash
docker compose \
  -f docker-compose.cloud.yml \
  -f docker-compose.cloud.local.yml \
  config --quiet
```

This validates the Compose configuration without starting containers
or establishing a database connection.

#### Build the Application Image

```bash
docker compose \
  -f docker-compose.cloud.yml \
  -f docker-compose.cloud.local.yml \
  build producer
```

#### Start the Local Proxy and Dashboard

```bash
docker compose \
  -f docker-compose.cloud.yml \
  -f docker-compose.cloud.local.yml \
  up -d cloud-sql-proxy dashboard
```

Open the dashboard at:

http://localhost:8501

#### Shared Database Safety

Although the application containers run locally, the database
connection targets the shared cloud database.

- Use an authorized read-only PostgreSQL account for dashboard development.
- Do not run database migrations without team approval.
- Do not start additional producers or consumers unnecessarily.
- Do not modify or delete shared historical observations.
- Coordinate integration tests with other team members.

Running additional streaming services may introduce overlapping
collection cycles and unnecessary database activity.

#### Stop the Local Cloud Application

```bash
docker compose \
  -f docker-compose.cloud.yml \
  -f docker-compose.cloud.local.yml \
  stop dashboard cloud-sql-proxy
```

This stops the selected local Compose project services without
stopping the remote Cloud SQL instance or cloud VM.

#### Security Limitations and Future Improvements

The current local override uses a long-lived service account JSON key.

Although the credential file is mounted read-only and stored outside
the repository, it remains a sensitive authentication credential.

Future improvements should evaluate:

- Keyless authentication.
- Short-lived Google Cloud credentials.
- Service account impersonation.
- Dedicated read-only dashboard database accounts.
- A shared, sanitized local override example.
- Project-wide Git exclusions for sensitive local configuration.

These improvements are outside the scope of the current
documentation-only update.

---

## 7. Connect to the Cloud VM

From an authorized workstation:

```bash
gcloud compute ssh paris-bike-flow-vm \
  --project=YOUR_PROJECT_ID \
  --zone=YOUR_VM_ZONE
```

Verify that the terminal is connected to the intended VM:

```bash
hostname
pwd
```

Navigate to the repository checkout:

```bash
cd ~/code/paris-bike-flow
```

The checkout path may differ between developers.

For a new VM checkout:

```bash
mkdir -p ~/code
cd ~/code
git clone https://github.com/paris-bike-flow-team/paris-bike-flow.git
cd paris-bike-flow
```

Repository authentication must be configured if the repository is private.

Verify the repository version:

```bash
git status -sb
git log -1 --oneline
```

Verify Docker availability:

```bash
docker --version
docker compose version
```

Do not create additional VMs or Cloud SQL instances without confirming that they are required.

## 8. Cloud Database Initialization

### 8.1 Database Schema

Unlike the local PostgreSQL container, Cloud SQL does not automatically execute the repository initialization scripts.

The following scripts define the required tables:

- `database/schema.sql`
- `database/stations_schema.sql`

An authorized database administrator must initialize the schema before starting the application against a new database.

### 8.2 Host-Side Cloud SQL Auth Proxy

A separate host-side Cloud SQL Auth Proxy can be used for administrative database access.

Install the official Cloud SQL Auth Proxy binary appropriate for the host operating system and architecture.

Example:

```bash
cloud-sql-proxy \
  --address 127.0.0.1 \
  --port 5433 \
  YOUR_PROJECT_ID:YOUR_REGION:YOUR_SQL_INSTANCE
```

Keep the proxy running in a dedicated terminal.

The proxy must have valid Google Cloud credentials and network access to the Cloud SQL instance.

The instance must support the selected connectivity method.

### 8.3 Connect to PostgreSQL

In another terminal:

```bash
psql \
  -h 127.0.0.1 \
  -p 5433 \
  -U YOUR_DATABASE_USER \
  -d velib
```

Enter the database password when prompted.

Verify the connection:

```sql
SELECT current_database(), current_user;
```

List existing tables:

```sql
\dt public.*
```

If the required tables already exist, do not recreate the database.

Exit:

```sql
\q
```

### 8.4 Initialize a New Database

Only execute the following commands when initializing a new database or applying an explicitly reviewed schema change.

```bash
psql \
  -h 127.0.0.1 \
  -p 5433 \
  -U YOUR_DATABASE_USER \
  -d velib \
  -v ON_ERROR_STOP=1 \
  -f database/schema.sql
```

```bash
psql \
  -h 127.0.0.1 \
  -p 5433 \
  -U YOUR_DATABASE_USER \
  -d velib \
  -v ON_ERROR_STOP=1 \
  -f database/stations_schema.sql
```

The database user must have the required schema creation privileges.

Verify the resulting schema before continuing.

### 8.5 Load Cloud Station Metadata

Configure the host-side `.env`:

```dotenv
POSTGRES_TARGET=cloud
CLOUD_POSTGRES_HOST=127.0.0.1
CLOUD_POSTGRES_PORT=5433
CLOUD_POSTGRES_DB=velib
```

Supply the authorized database username and password separately.

Ensure the host-side proxy is running.

From the repository root:

```bash
source .venv/bin/activate
python -m database.load_stations
```

The loader updates existing station metadata.

Do not execute it unnecessarily against a shared production database.

### 8.6 Historical Data Initialization

Historical ingestion is implemented in:

`ingest.py`

It uses historical Parquet files, Google Cloud authentication, Secret Manager and PostgreSQL bulk loading.

Historical ingestion is a separate batch operation and is not required to start the live streaming services.

Refer to the [Historical Ingestion Guide](../guide.md) for the ingestion workflow.

That guide is scheduled for revision and relocation during the documentation sprint.

Verify its authentication instructions against the current ingestion source code before executing the historical import.

## 9. Cloud Application Deployment

### 9.1 Configure the VM Environment

On the VM, verify that the repository contains a valid `.env` file.

If the file does not exist:

```bash
cp .env.example .env
chmod 600 .env
```

Configure:

- Cloud SQL instance connection name.
- Cloud database name.
- Authorized database username.
- Database password.
- RabbitMQ username.
- RabbitMQ password.
- Streaming interval.

Never copy credentials into Git commits or shared terminal screenshots.

### 9.2 Validate the Cloud Compose Configuration

```bash
docker compose -f docker-compose.cloud.yml config --quiet
```

This validates the Compose configuration without displaying resolved credentials.

### 9.3 Build the Cloud Application Image

```bash
docker compose -f docker-compose.cloud.yml build producer
```

The resulting application image is:

`paris-bike-flow:cloud`

The consumer and dashboard reuse this image.

### 9.4 Start Cloud Infrastructure

```bash
docker compose -f docker-compose.cloud.yml up -d \
  cloud-sql-proxy rabbitmq
```

Check the service status:

```bash
docker compose -f docker-compose.cloud.yml ps
```

Inspect the proxy logs:

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=30 cloud-sql-proxy
```

Inspect RabbitMQ logs:

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=30 rabbitmq
```

Resolve authentication or connectivity errors before starting the remaining services.

The Compose configuration checks RabbitMQ health but does not define a database readiness health check for the Cloud SQL proxy.

A running proxy container alone does not prove that PostgreSQL is accessible.

### 9.5 Start Application Services

```bash
docker compose -f docker-compose.cloud.yml up -d \
  producer consumer dashboard
```

Check all services:

```bash
docker compose -f docker-compose.cloud.yml ps
```

The expected running services are:

| Service | Responsibility |
|---|---|
| cloud-sql-proxy | Cloud SQL connectivity |
| rabbitmq | Message buffering |
| producer | Live API polling |
| consumer | Database ingestion |
| dashboard | Interactive visualization |

### 9.6 Verify Streaming Activity

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=30 producer consumer
```

Expected behavior:

- Producer requests station availability.
- Producer publishes a complete station snapshot.
- Consumer receives the snapshot.
- Consumer inserts observations into PostgreSQL.
- Consumer acknowledges the successfully processed message.

An example successful consumer log from the reference project is:

```text
Inserted 1526/1526 observations
```

The number of observations can vary depending on the source response.

## 10. Access the Cloud Dashboard

### 10.1 SSH Port Forwarding

The cloud dashboard is bound to the VM loopback interface:

`127.0.0.1:8501`

It is not directly exposed through a public host port.

From a separate terminal on the local workstation:

```bash
gcloud compute ssh paris-bike-flow-vm \
  --project=YOUR_PROJECT_ID \
  --zone=YOUR_VM_ZONE \
  -- -N -L 8501:127.0.0.1:8501
```

Keep this terminal running while using the dashboard.

Open:

http://localhost:8501

The SSH tunnel forwards the local browser connection to the dashboard running on the cloud VM.

### 10.2 Alternative Local Port

If port 8501 is already occupied on the workstation:

```bash
gcloud compute ssh paris-bike-flow-vm \
  --project=YOUR_PROJECT_ID \
  --zone=YOUR_VM_ZONE \
  -- -N -L 8502:127.0.0.1:8501
```

Open:

http://localhost:8502

### 10.3 RabbitMQ Management Access

The RabbitMQ management interface is also bound to the VM loopback interface.

Create a separate SSH tunnel:

```bash
gcloud compute ssh paris-bike-flow-vm \
  --project=YOUR_PROJECT_ID \
  --zone=YOUR_VM_ZONE \
  -- -N -L 15672:127.0.0.1:15672
```

Open:

http://localhost:15672

Use the authorized RabbitMQ account.

Do not expose the management interface publicly.

### 10.4 Close an SSH Tunnel

Press Ctrl+C in the terminal running the tunnel.

Closing the tunnel does not stop the remote application containers.

## 11. Deployment Verification

### 11.1 Container Status

```bash
docker compose -f docker-compose.cloud.yml ps
```

Verify that all five cloud services are running.

Check for repeatedly restarting or exited containers.

### 11.2 Application Logs

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=50 producer consumer dashboard
```

### 11.3 RabbitMQ Queue Status

```bash
docker compose -f docker-compose.cloud.yml exec rabbitmq \
  rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged consumers
```

Expected queue:

`velib_snapshots`

Interpretation:

- Ready messages are waiting to be consumed.
- Unacknowledged messages have been delivered but are not yet acknowledged.
- Consumers indicates active queue consumers.

A queue depth of zero can be normal when messages are processed quickly.

### 11.4 Database Connectivity

Using an authorized PostgreSQL session:

```sql
SELECT current_database(), current_user;
```

Verify station metadata:

```sql
SELECT COUNT(*) AS station_count
FROM public.stations;
```

Retrieve recent observations:

```sql
SELECT
    station_id,
    TO_TIMESTAMP(src_ts) AS observed_at,
    bikes,
    docks
FROM public.snapshots
ORDER BY src_ts DESC
LIMIT 10;
```

For large datasets, prefer station-specific queries that can use the existing composite index.

Example:

```sql
SELECT
    station_id,
    TO_TIMESTAMP(src_ts) AS observed_at,
    bikes,
    docks
FROM public.snapshots
WHERE station_id = (
    SELECT MIN(station_id)
    FROM public.stations
)
ORDER BY src_ts DESC
LIMIT 10;
```

Check freshness for the selected station:

```sql
SELECT
    station_id,
    TO_TIMESTAMP(MAX(src_ts)) AS latest_observation,
    ROUND(
        EXTRACT(EPOCH FROM NOW()) - MAX(src_ts)
    ) AS age_seconds
FROM public.snapshots
WHERE station_id = (
    SELECT MIN(station_id)
    FROM public.stations
)
GROUP BY station_id;
```

The selected station is only an example.

If that station is inactive, select another station known to have current observations.

Avoid repeatedly running full-table counts or unrestricted aggregations against the large shared snapshots table.

### 11.5 Dashboard Verification

Verify the following:

- Dashboard opens successfully.
- Live station map is displayed.
- Station markers contain availability information.
- Station search and filters respond.
- Freshness information is displayed.
- Historical station selection works.
- Historical charts display available observations.
- CSV export works.
- Missing observations are handled without misleading zero values.

### 11.6 Deployment Acceptance Checklist

- [ ] Correct repository version deployed.
- [ ] Environment configuration validated.
- [ ] Cloud SQL proxy connected.
- [ ] RabbitMQ running.
- [ ] Producer publishing snapshots.
- [ ] Consumer inserting observations.
- [ ] Station metadata available.
- [ ] Dashboard accessible.
- [ ] Freshness indicators functioning.
- [ ] Historical analytics accessible.
- [ ] No credentials exposed in logs or documentation.

## 12. Updating an Existing Deployment

### 12.1 Check the Repository

Before updating:

```bash
git status -sb
git log -1 --oneline
```

Do not overwrite uncommitted changes.

### 12.2 Synchronize the Repository

```bash
git switch main
git pull --ff-only origin main
```

### 12.3 Documentation-Only Changes

If the update contains only documentation or comments that do not affect application behavior, rebuilding or restarting the running application is generally unnecessary.

### 12.4 Application Code Changes

For reviewed application changes:

```bash
docker compose -f docker-compose.cloud.yml config --quiet
```

```bash
docker compose -f docker-compose.cloud.yml build producer
```

```bash
docker compose -f docker-compose.cloud.yml up -d \
  producer consumer dashboard
```

Docker Compose recreates affected containers when their image or configuration changes.

Review database schema changes separately before deploying them.

### 12.5 Post-Deployment Verification

```bash
docker compose -f docker-compose.cloud.yml ps
```

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=30 producer consumer dashboard
```

Verify the dashboard and database observations.

Record the deployed Git commit:

```bash
git rev-parse --short HEAD
```

### 12.6 Rollback Considerations

Record the previous working Git commit before deploying application changes.

If a deployment fails, an authorized operator can rebuild and redeploy a previously verified application version.

Database schema changes require a separate rollback strategy.

Do not assume that rolling back application code automatically reverses database changes.

## 13. Safe Shutdown

### 13.1 Stop Local Services

Stop the producer first:

```bash
docker compose stop producer
```

Allow the consumer to finish processing pending messages where possible.

Inspect queue depth:

```bash
docker compose exec rabbitmq \
  rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged
```

Stop the remaining services:

```bash
docker compose --profile app stop
```

Verify:

```bash
docker compose --profile app ps
```

### 13.2 Stop Cloud Services

On the VM:

```bash
docker compose -f docker-compose.cloud.yml stop producer
```

Inspect the remaining messages:

```bash
docker compose -f docker-compose.cloud.yml exec rabbitmq \
  rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged
```

If possible, allow the consumer to finish processing the pending queue.

Then stop the remaining services:

```bash
docker compose -f docker-compose.cloud.yml stop \
  consumer dashboard rabbitmq cloud-sql-proxy
```

Verify:

```bash
docker compose -f docker-compose.cloud.yml ps
```

### 13.3 Persistent Data

The local deployment uses:

- postgres_data
- rabbitmq_data

The cloud deployment uses:

- rabbitmq_cloud_data

These are named Docker volumes.

Stopping containers preserves these volumes.

The Cloud SQL database is independent of the application containers.

Stopping the cloud application does not delete the Cloud SQL database.

### 13.4 Destructive Commands to Avoid

Do not execute the following commands during routine shutdown:

```bash
docker compose down -v
docker volume prune
docker system prune --volumes
```

These commands can remove persistent data or resources required by the project.

Deleting Cloud SQL instances or databases must never be part of routine application shutdown.

### 13.5 Disconnect from the VM

```bash
exit
```

Closing the SSH connection does not stop the VM or its running containers.

### 13.6 Stop the Cloud VM

Only stop the shared VM after coordinating with the team.

From an authorized workstation:

```bash
gcloud compute instances stop paris-bike-flow-vm \
  --project=YOUR_PROJECT_ID \
  --zone=YOUR_VM_ZONE
```

Stopping the VM interrupts live ingestion and dashboard availability.

Cloud SQL remains a separate resource and may continue running and generating costs.

## 14. Security and Credential Management

### 14.1 Security Principles

The project follows these principles:

- Keep credentials outside version control.
- Use environment-based application configuration.
- Restrict cloud resource permissions.
- Authenticate database connections.
- Restrict application port exposure.
- Use read-only dashboard transactions.
- Run Python application containers as a non-root user.

### 14.2 Cloud SQL Auth Proxy

The Cloud SQL Auth Proxy provides authenticated and encrypted connectivity to Cloud SQL.

It does not replace PostgreSQL database authentication.

Both mechanisms must succeed:

1. Google Cloud authorization.
2. PostgreSQL database authentication.

### 14.3 Database Roles

Recommended separation of responsibilities:

| Role | Intended access |
|---|---|
| Database administrator | Schema management and administration |
| Streaming writer | Required snapshot insertion privileges |
| Historical ingestion writer | Required staging and bulk-loading privileges |
| Dashboard reader | SELECT privileges |
| Team analytics reader | SELECT privileges |

This table describes the recommended role design.

The current cloud Compose configuration uses the same database credential variables for the consumer and dashboard.

Separate application credentials remain a future security improvement.

### 14.4 Read-Only Dashboard Transactions

The dashboard database module explicitly sets transactions to read-only.

It also configures:

- Five-second connection timeout.
- Fifteen-second SQL statement timeout.
- UTC database session timezone.

UTC stands for Coordinated Universal Time.

Application-level read-only transactions provide protection against accidental writes.

They do not replace database-level privilege restrictions.

### 14.5 Secret Manager

The historical ingestion implementation retrieves authorized credentials through Google Secret Manager.

Secret access should be granted only to the identities that require it.

The streaming and dashboard Compose services currently receive database credentials through environment variables.

Do not describe the entire platform as using Secret Manager for all credentials.

### 14.6 Credential Handling

Never:

- Commit `.env` files.
- Commit service account keys.
- Include passwords in screenshots.
- Share access tokens in team messages.
- Print resolved Compose configuration containing secrets.
- Grant unrestricted database access unnecessarily.

Environment variables are not a complete secret management solution.

Authorized Docker administrators may be able to inspect container environment values.

## 15. Troubleshooting

### 15.1 Docker Is Not Running

Symptom:

Docker commands cannot connect to the Docker daemon.

Check:

```bash
docker info
```

Start Docker Desktop or the appropriate Docker service.

### 15.2 Port Already in Use

Symptoms:

- PostgreSQL cannot bind port 5432.
- RabbitMQ cannot bind port 5672.
- Dashboard cannot bind port 8501.

Check running containers:

```bash
docker ps
```

On macOS or Linux with lsof installed:

```bash
lsof -nP -iTCP:8501 -sTCP:LISTEN
```

Identify the conflicting process before stopping anything.

Do not terminate unrelated services.

### 15.3 PostgreSQL Authentication Failure

Possible causes:

- Incorrect database username.
- Incorrect database password.
- Incorrect database name.
- Incorrect environment target.
- Existing local PostgreSQL volume initialized with different credentials.

Verify the environment configuration without displaying passwords.

Changing the PostgreSQL initialization password in `.env` does not automatically change the password of an existing database user.

### 15.4 Cloud SQL Proxy Authentication Failure

Check:

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=50 cloud-sql-proxy
```

Possible causes:

- Missing Google Cloud credentials.
- Incorrect Cloud SQL instance connection name.
- Missing Cloud SQL Client permissions.
- Incorrect VM service account configuration.
- Insufficient access scopes.
- Network connectivity restrictions.

Verify cloud identity and permissions before changing the application configuration.

### 15.5 RabbitMQ Authentication Failure

Check:

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=50 rabbitmq producer consumer
```

Verify that all services use matching RabbitMQ credentials.

An existing RabbitMQ volume may retain previously configured users and passwords.

Changing default credentials in `.env` does not necessarily update existing broker accounts.

### 15.6 Consumer Is Not Processing Messages

Check the consumer logs:

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=50 consumer
```

Inspect the queue:

```bash
docker compose -f docker-compose.cloud.yml exec rabbitmq \
  rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged consumers
```

Possible causes:

- Database connectivity failure.
- Invalid message.
- Database schema mismatch.
- Consumer restart loop.
- Missing database privileges.

Do not purge the queue as a first troubleshooting step.

### 15.7 Dashboard Is Empty

Possible causes:

- Station metadata has not been loaded.
- No snapshots have been collected.
- Incorrect database configuration.
- Missing observations for the selected station.
- Historical date range contains no observations.

Verify station metadata and streaming logs.

### 15.8 Dashboard Is Stale

Check:

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=50 producer consumer
```

Verify:

- Producer can reach the external API.
- RabbitMQ is accepting messages.
- Consumer is processing messages.
- PostgreSQL is accepting transactions.
- Observation timestamps are current.

The dashboard freshness indicator is not a substitute for infrastructure monitoring.

### 15.9 SSH Tunnel Is Not Working

Verify:

- VM is running.
- User has SSH access.
- Correct project and zone are selected.
- Dashboard container is running.
- Local port is available.

Check the dashboard from inside the VM:

```bash
curl -I http://127.0.0.1:8501
```

If the dashboard responds on the VM but not on the workstation, investigate the SSH tunnel.

### 15.10 Historical Loader Service Fails

The local Compose historical-loader service currently references:

`historical/loader.py`

This file does not exist in the current implementation.

The actual historical ingestion entry point is:

`ingest.py`

Use the separately documented historical ingestion workflow.

Do not activate the historical Compose profile until its configuration is corrected and tested.

## 16. Cloud Cost Management

The main potential cost sources are:

- Compute Engine VM runtime.
- Persistent VM disks.
- Cloud SQL instance runtime.
- Cloud SQL storage.
- Database backups.
- Network traffic.
- Secret Manager usage.
- Cloud logging.

Stopping application containers does not stop cloud resource billing.

Stopping the VM can reduce compute charges, but persistent disks and other resources may continue generating costs.

Cloud SQL must be managed independently.

Before stopping or modifying shared cloud resources:

1. Coordinate with the team.
2. Confirm that no historical ingestion is running.
3. Check pending RabbitMQ messages.
4. Stop application services safely.
5. Review the Google Cloud Billing dashboard.
6. Confirm which resources must remain available.

Do not delete shared resources solely to reduce costs.

## 17. Known Deployment Limitations

| Limitation | Current status |
|---|---|
| Historical Compose loader entry point | Outdated placeholder |
| Cloud SQL proxy readiness | No explicit database readiness health check |
| Application database credentials | Shared consumer and dashboard variables |
| Python dependencies | Not fully pinned in requirements.txt |
| Automated deployment pipeline | Not implemented |
| Public dashboard hosting | Not implemented |
| Multi-node application deployment | Not implemented |
| Automated failure alerting | Not implemented |
| Publisher confirmations | Planned |
| Bounded retries | Planned |
| Exponential backoff | Planned |
| Dead-letter queue | Planned |

These limitations are documented to distinguish the current implementation from future improvements.

They should be addressed through separate reviewed engineering tasks.

## 18. Related Documentation

- [System Architecture](ARCHITECTURE.md)
- [Data Contract](DATA_CONTRACT.md)
- [Historical Dashboard](HISTORICAL_DASHBOARD.md)
- [Historical Ingestion Guide](../guide.md)
- [Team Workflow](TEAM_WORKFLOW.md)

The operational runbook, streaming documentation and additional engineering documents will be linked as they are completed.

## 19. Official Technical References

- Docker documentation: https://docs.docker.com/
- Docker Compose: https://docs.docker.com/compose/
- PostgreSQL: https://www.postgresql.org/docs/
- RabbitMQ: https://www.rabbitmq.com/docs
- Google Compute Engine: https://cloud.google.com/compute/docs
- Cloud SQL Auth Proxy: https://cloud.google.com/sql/docs/postgres/sql-proxy
- Google Cloud authentication: https://cloud.google.com/docs/authentication
- Google Secret Manager: https://cloud.google.com/secret-manager/docs
- Streamlit: https://docs.streamlit.io/

---

Project: Paris Bike Flow

Document: Deployment Guide

Version: 1.0

Status: Current MVP deployment documentation

Reference implementation: Git commit 37dbe3e
