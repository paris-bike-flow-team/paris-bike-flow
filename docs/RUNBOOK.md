
# Paris Bike Flow — Operational Runbook

## 1. Purpose

This runbook describes how to monitor, maintain and recover the Paris Bike Flow platform during normal operation and operational incidents.

It covers:

- Daily health checks.
- Streaming pipeline monitoring.
- Data freshness and quality.
- Database performance.
- Incident investigation.
- Service recovery.
- Safe shutdown.
- Operational responsibilities.

For initial installation and configuration, refer to [DEPLOYMENT.md](DEPLOYMENT.md).

For system design and architectural decisions, refer to [ARCHITECTURE.md](ARCHITECTURE.md).

## 2. Operational Environment

The reference cloud deployment consists of five Docker Compose services.

| Service | Responsibility |
|---|---|
| cloud-sql-proxy | Secure Cloud SQL connectivity |
| rabbitmq | Message buffering and delivery |
| producer | Live station data collection |
| consumer | PostgreSQL ingestion |
| dashboard | Live and historical visualization |

The PostgreSQL database runs independently in Google Cloud SQL.

### 2.1 Operational Data Flow

```mermaid
flowchart LR
    API["Velib API"] --> P["Producer"]
    P --> MQ["RabbitMQ"]
    MQ --> C["Consumer"]
    C --> PX["Cloud SQL Proxy"]
    PX --> DB[("PostgreSQL")]
    DB --> D["Streamlit Dashboard"]
    D --> U["User"]
```

API stands for Application Programming Interface.

An incident can occur at any stage of this pipeline.

Investigate the affected stage before restarting services.

### 2.2 Command Conventions

Unless stated otherwise:

- Docker commands are executed on the cloud virtual machine.
- Commands are executed from the repository root.
- SQL commands are executed through an authorized PostgreSQL connection.
- Cloud commands are executed from an authenticated workstation.
- The cloud Compose configuration is docker-compose.cloud.yml.

For local development, use docker-compose.yml instead.

## 3. Daily Operational Checklist

The following checks should be performed when starting an operational session.

### 3.1 Verify the Environment

```bash
hostname
pwd
git status -sb
git log -1 --oneline
```

Confirm that the correct virtual machine, repository and application version are being used.

### 3.2 Check Container Status

```bash
docker compose -f docker-compose.cloud.yml ps -a
```

Expected:

- Cloud SQL proxy is running.
- RabbitMQ is running and healthy.
- Producer is running.
- Consumer is running.
- Dashboard is running.

Investigate any exited or repeatedly restarting containers.

### 3.3 Check Recent Streaming Activity

```bash
docker compose -f docker-compose.cloud.yml logs \
  --since=5m producer consumer
```

Expected producer output:

```text
Published snapshot: 1526 stations
Snapshot timestamp: ...
```

Expected consumer output:

```text
Inserted 1526/1526 observations | duplicates=0
```

These are illustrative outputs from the reference deployment.

The number of stations may change.

### 3.4 Check RabbitMQ Queue

```bash
docker compose -f docker-compose.cloud.yml exec rabbitmq \
  rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged consumers
```

Expected queue:

`velib_snapshots`

During normal operation:

- The consumer is connected.
- Pending messages are processed continuously.
- Queue depth does not increase indefinitely.

### 3.5 Check Dashboard Availability

From the virtual machine:

```bash
curl -I http://127.0.0.1:8501
```

Then open the dashboard through the configured SSH tunnel.

SSH stands for Secure Shell.

Verify:

- Live map loads.
- Station information is visible.
- Freshness indicators are available.
- Station search works.
- Historical charts are accessible.

### 3.6 Daily Checklist

- [ ] Correct environment confirmed.
- [ ] All required containers running.
- [ ] RabbitMQ healthy.
- [ ] Producer publishing snapshots.
- [ ] Consumer inserting observations.
- [ ] Queue backlog stable.
- [ ] Database accessible.
- [ ] Live data fresh.
- [ ] Dashboard accessible.
- [ ] No recurring errors in logs.

## 4. Operational Indicators

The following indicators help evaluate system health.

KPI stands for Key Performance Indicator.

| Indicator | Expected behavior |
|---|---|
| Producer polling interval | Configured to 60 seconds by default |
| Observations per snapshot | Approximately 1,526 in the reference dataset |
| Consumer availability | Active during normal streaming |
| Queue backlog | Stable or decreasing |
| Database insertion | Successful committed transactions |
| Duplicate handling | Duplicate observations safely ignored |
| Pipeline freshness | Normally within 120 seconds |
| Dashboard availability | Accessible during operation |

These are operational expectations, not guaranteed Service Level Agreements (SLAs).

The project does not currently implement centralized monitoring or automated alerting.

### 4.1 Pipeline Freshness

Pipeline freshness measures the elapsed time since the observation was collected.

The implemented thresholds are:

| Status | Observation age |
|---|---|
| Fresh | 0–120 seconds |
| Delayed | More than 120 and up to 300 seconds |
| Stale | More than 300 seconds |
| Unknown | Missing or negative age |

These thresholds are implemented in:

`dashboard/freshness.py`

### 4.2 Source Freshness

Source freshness measures the elapsed time since the station last reported its status.

Pipeline freshness and source freshness are different indicators.

A fresh pipeline can successfully collect station information that is already outdated at the source.

Therefore, a stale station report does not automatically indicate a streaming pipeline failure.

### 4.3 Expected Data Growth

Assuming 1,526 observations per snapshot and exactly one snapshot per minute:

| Period | Theoretical observations |
|---|---:|
| One minute | 1,526 |
| One hour | 91,560 |
| One day | 2,197,440 |
| 30 days | 65,923,200 |
| 365 days | 802,065,600 |

Actual growth depends on:

- Source station count.
- API response time.
- Publishing duration.
- Service availability.
- Duplicate observations.
- Polling configuration.

These figures are capacity-planning estimates, not measured ingestion results.

## 5. Incident Investigation

### 5.1 Incident Classification

The following severity levels are proposed for team operations.

| Severity | Description | Example |
|---|---|---|
| P1 — Critical | Major service unavailable | Database unavailable or entire platform stopped |
| P2 — High | Important functionality degraded | Consumer stopped or queue growing continuously |
| P3 — Medium | Partial functionality affected | Historical query timeout |
| P4 — Low | Minor issue | Incorrect display label or isolated visualization issue |

P stands for Priority.

The severity should reflect the actual impact rather than the technical error alone.

### 5.2 Investigation Workflow

```mermaid
flowchart TD
    A["Incident detected"] --> B["Check container status"]
    B --> C{"Containers running?"}
    C -->|No| D["Inspect failed service logs"]
    C -->|Yes| E["Check producer activity"]
    E --> F{"Snapshots published?"}
    F -->|No| G["Investigate API or broker"]
    F -->|Yes| H["Check RabbitMQ queue"]
    H --> I{"Backlog growing?"}
    I -->|Yes| J["Investigate consumer and database"]
    I -->|No| K["Verify database freshness"]
    K --> L["Verify dashboard and SSH tunnel"]
    D --> M["Apply targeted recovery"]
    G --> M
    J --> M
    L --> M
    M --> N["Validate recovery"]
    N --> O["Document incident"]
```

### 5.3 General Recovery Principles

1. Identify the affected component.
2. Collect relevant logs before restarting.
3. Determine the probable cause.
4. Apply the smallest safe corrective action.
5. Verify that the system has recovered.
6. Document the incident and follow-up actions.

Avoid restarting the entire platform when only one component is affected.

## 6. Incident: Producer Is Not Publishing

### Symptoms

- No recent producer logs.
- No new snapshots.
- Database freshness becomes delayed or stale.
- RabbitMQ queue receives no new messages.

### Investigation

```bash
docker compose -f docker-compose.cloud.yml ps -a producer
```

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=100 producer
```

Possible causes:

- External API unavailable.
- Network connectivity problem.
- Invalid API response.
- RabbitMQ authentication failure.
- RabbitMQ connection failure.
- Incorrect environment configuration.

### Existing Recovery Behavior

The producer catches supported request, data parsing and RabbitMQ errors.

After a handled error, it waits for the configured polling interval and attempts another iteration.

It does not currently implement exponential backoff or publisher confirmations.

### Recovery

Resolve the underlying problem first.

If a restart is required:

```bash
docker compose -f docker-compose.cloud.yml restart producer
```

### Validation

```bash
docker compose -f docker-compose.cloud.yml logs \
  --since=3m producer consumer
```

Confirm that:

- New snapshots are published.
- The consumer receives observations.
- Database timestamps advance.

Observations missed during an API outage are not automatically reconstructed by the live producer.

## 7. Incident: RabbitMQ Is Unavailable

### Symptoms

- Producer reports connection errors.
- Consumer cannot connect.
- RabbitMQ health check fails.
- Streaming stops.

### Investigation

```bash
docker compose -f docker-compose.cloud.yml ps -a rabbitmq
```

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=100 rabbitmq
```

Check broker health:

```bash
docker compose -f docker-compose.cloud.yml exec rabbitmq \
  rabbitmq-diagnostics -q ping
```

Check available disk space:

```bash
df -h
```

### Recovery

After identifying and resolving the cause:

```bash
docker compose -f docker-compose.cloud.yml up -d rabbitmq
```

If the running broker requires a restart:

```bash
docker compose -f docker-compose.cloud.yml restart rabbitmq
```

Wait for RabbitMQ to become healthy.

Verify producer and consumer connectivity.

Restart the affected application service only if necessary.

### Data Protection

The queue is durable and messages are published as persistent messages.

RabbitMQ data is stored in a named Docker volume.

However, publisher confirmations are not currently implemented.

Therefore, successful execution of the producer publish call is not proof of confirmed durable broker acceptance.

Never delete the RabbitMQ volume as a routine recovery action.

## 8. Incident: RabbitMQ Queue Backlog Is Growing

### Symptoms

- Ready message count increases continuously.
- Consumer processing cannot keep up.
- Database observations become delayed.

### Investigation

```bash
docker compose -f docker-compose.cloud.yml exec rabbitmq \
  rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged consumers
```

Interpret the output:

| Observation | Possible explanation |
|---|---|
| Ready messages increasing | Consumer unavailable or processing too slowly |
| Consumers equal zero | Consumer disconnected |
| One unacknowledged message for an extended period | Slow or blocked consumer processing |
| Ready messages decreasing | Consumer is processing the backlog |
| Queue empty | Normal if messages are processed promptly |

The current consumer uses a prefetch count of one.

This limits the number of unacknowledged messages delivered to each consumer.

Inspect consumer logs:

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=100 consumer
```

Inspect resource usage:

```bash
docker stats --no-stream
```

### Recovery

If the backlog is caused by a database failure, restore database connectivity first.

If continued publishing increases operational risk, coordinate with the team and temporarily stop the producer:

```bash
docker compose -f docker-compose.cloud.yml stop producer
```

Allow the consumer to process pending messages.

After the backlog stabilizes:

```bash
docker compose -f docker-compose.cloud.yml up -d producer
```

Stopping the producer creates a gap in live collection.

Do not purge the queue to hide a backlog.

## 9. Incident: Consumer Cannot Write to PostgreSQL

### Symptoms

- Consumer reports database errors.
- Messages remain in RabbitMQ.
- Database timestamps stop advancing.
- Consumer repeatedly exits or restarts.

### Investigation

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=100 consumer cloud-sql-proxy
```

Possible causes:

- Cloud SQL unavailable.
- Cloud SQL proxy authentication failure.
- Incorrect database credentials.
- Missing database privileges.
- Database schema mismatch.
- Database resource exhaustion.

### Existing Recovery Behavior

The consumer processes each snapshot inside a PostgreSQL transaction.

If a database operation fails:

1. The transaction is rolled back.
2. The consumer negatively acknowledges the message.
3. RabbitMQ is instructed to requeue the message.
4. The consumer stops consuming.
5. Docker restart policy may restart the consumer process.

ACK stands for Acknowledgment.

NACK stands for Negative Acknowledgment.

### Recovery

Restore the database connection or correct the database error.

If required:

```bash
docker compose -f docker-compose.cloud.yml up -d consumer
```

Or restart the existing consumer:

```bash
docker compose -f docker-compose.cloud.yml restart consumer
```

### Validation

Confirm that:

- Consumer connects successfully.
- Pending messages are processed.
- PostgreSQL transactions commit.
- Database freshness improves.
- Queue backlog decreases.

### Current Limitation

The consumer does not currently implement bounded retries.

A persistent database error may therefore cause repeated redelivery and restart cycles.

Investigate recurring failures rather than allowing indefinite unsuccessful processing.

## 10. Incident: Invalid or Duplicate Messages

### 10.1 Invalid Messages

The consumer validates incoming JSON snapshots.

JSON stands for JavaScript Object Notation.

If snapshot parsing or validation raises a handled error:

- The consumer logs the error.
- The message is negatively acknowledged.
- The message is not requeued.

Inspect the logs:

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=100 consumer
```

Look for:

```text
Invalid snapshot:
```

The current implementation does not configure a Dead Letter Queue (DLQ).

Consequently, rejected messages are not retained in a dedicated recovery queue.

This is a known reliability limitation.

### 10.2 Duplicate Messages

The snapshots table enforces uniqueness using:

```sql
UNIQUE (station_id, src_ts)
```

The consumer inserts observations using:

```sql
ON CONFLICT (station_id, src_ts) DO NOTHING
```

If a previously committed message is delivered again, existing observations are ignored.

An illustrative duplicate-processing log is:

```text
Inserted 0/1526 observations | duplicates=1526
```

This can be expected during message redelivery.

An occasional duplicate is not necessarily an incident.

A sustained increase in duplicates should be investigated.

### 10.3 Delivery Semantics

The consumer acknowledges messages only after successful database commit.

This supports safe redelivery and idempotent database insertion.

Idempotency means repeating an operation does not create additional unintended effects.

The current design does not guarantee end-to-end exactly-once delivery.

## 11. Database Health and Performance

### 11.1 Verify Database Connection

From an authorized PostgreSQL session:

```sql
SELECT
    current_database(),
    current_user,
    NOW();
```

### 11.2 Verify Station Metadata

```sql
SELECT COUNT(*) AS station_count
FROM public.stations;
```

### 11.3 Inspect Recent Station Observations

Replace the example station identifier with a known active station.

```sql
SELECT
    station_id,
    TO_TIMESTAMP(src_ts) AS observed_at,
    bikes,
    docks,
    mechanical,
    ebike
FROM public.snapshots
WHERE station_id = 12345
ORDER BY src_ts DESC
LIMIT 10;
```

The example station identifier is a placeholder.

### 11.4 Measure Station Freshness

```sql
SELECT
    station_id,
    TO_TIMESTAMP(MAX(src_ts)) AS latest_observation,
    ROUND(
        EXTRACT(EPOCH FROM NOW()) - MAX(src_ts)
    ) AS age_seconds
FROM public.snapshots
WHERE station_id = 12345
GROUP BY station_id;
```

Use a station known to be active.

A single station check is not sufficient to establish freshness across the entire network.

### 11.5 Inspect Database Size

```sql
SELECT pg_size_pretty(
    pg_database_size(current_database())
) AS database_size;
```

Inspect snapshots table size, including indexes:

```sql
SELECT pg_size_pretty(
    pg_total_relation_size('public.snapshots')
) AS snapshots_total_size;
```

### 11.6 Inspect Table and Index Sizes

```sql
SELECT
    pg_size_pretty(
        pg_table_size('public.snapshots')
    ) AS table_size,
    pg_size_pretty(
        pg_indexes_size('public.snapshots')
    ) AS index_size;
```

### 11.7 Inspect Existing Indexes

```sql
SELECT
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'snapshots';
```

The current schema includes indexes involving station_id and src_ts.

These support station-specific time-series queries.

### 11.8 Inspect Query Execution Plan

```sql
EXPLAIN
SELECT
    src_ts,
    bikes,
    docks
FROM public.snapshots
WHERE station_id = 12345
ORDER BY src_ts DESC
LIMIT 10;
```

EXPLAIN displays the planned execution strategy without executing the query.

For controlled performance testing, EXPLAIN ANALYZE can provide actual execution measurements.

EXPLAIN ANALYZE executes the query and should be used carefully against the shared database.

### 11.9 Inspect Active Database Sessions

```sql
SELECT
    state,
    COUNT(*) AS connections
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY connections DESC;
```

Visibility may depend on database permissions.

### 11.10 Inspect Table Statistics

```sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_autovacuum,
    last_autoanalyze
FROM pg_stat_user_tables
WHERE relname IN ('stations', 'snapshots');
```

The row counts in these statistics are estimates.

They should not be presented as exact observation counts.

### 11.11 Performance Precautions

The historical dataset contains tens of millions of observations.

Avoid unnecessary:

- Full-table scans.
- Repeated exact counts of the snapshots table.
- Unrestricted historical aggregations.
- Large exports.
- Index creation during active demonstrations.
- Unreviewed database maintenance commands.

Use station-specific and time-bounded queries where possible.

Database schema and index changes require separate engineering review.

## 12. Incident: Dashboard Is Unavailable or Stale

### 12.1 Dashboard Cannot Be Opened

Check the dashboard container:

```bash
docker compose -f docker-compose.cloud.yml ps -a dashboard
```

```bash
docker compose -f docker-compose.cloud.yml logs \
  --tail=100 dashboard
```

Check availability from the virtual machine:

```bash
curl -I http://127.0.0.1:8501
```

If the dashboard responds on the virtual machine but not on the workstation, investigate the SSH tunnel.

If a dashboard restart is required:

```bash
docker compose -f docker-compose.cloud.yml restart dashboard
```

Restarting the dashboard does not require restarting the streaming pipeline.

### 12.2 Dashboard Displays Stale Data

Investigate in the following order:

1. Producer publishing activity.
2. RabbitMQ queue status.
3. Consumer insertion logs.
4. Latest database observations.
5. Dashboard query results.
6. Dashboard cache behavior.
7. Source-reported station timestamps.

Do not assume that refreshing the browser resolves an ingestion failure.

### 12.3 Historical Charts Are Slow

Possible causes:

- Large historical date range.
- Database resource pressure.
- Slow aggregation.
- Missing or ineffective index usage.
- Concurrent historical ingestion.
- Database connectivity problems.

Reduce the selected date range and inspect the dashboard logs.

The historical dashboard currently limits selectable date ranges to 31 days.

Historical query results are cached for 60 seconds.

Station metadata and date bounds are cached for 300 seconds.

### 12.4 Database Query Timeout

The dashboard database module configures:

- Connection timeout: five seconds.
- SQL statement timeout: fifteen seconds.
- Read-only transactions.

A timeout protects the application from waiting indefinitely for a database operation.

Investigate the query and database workload before increasing timeout values.

## 13. Resource Monitoring

### 13.1 Container Resource Usage

```bash
docker stats --no-stream
```

Inspect:

- CPU utilization.
- Memory consumption.
- Network input and output.
- Block input and output.

CPU stands for Central Processing Unit.

### 13.2 Virtual Machine Resources

```bash
df -h
free -h
uptime
```

These commands display disk capacity, memory availability and system load on the Linux virtual machine.

### 13.3 Docker Storage Usage

```bash
docker system df
```

This displays storage used by images, containers, volumes and build cache.

Do not automatically delete resources based only on this output.

### 13.4 Container Restart Counts

```bash
docker compose -f docker-compose.cloud.yml ps -q |
while read -r container; do
  docker inspect \
    --format='{{.Name}} restart_count={{.RestartCount}}' \
    "$container"
done
```

Repeated restarts may indicate an unresolved application or infrastructure failure.

### 13.5 Cloud Resource Monitoring

Authorized operators should review:

- Compute Engine CPU and memory metrics, where available.
- Cloud SQL CPU utilization.
- Database memory utilization.
- Database storage consumption.
- Database connection count.
- Cloud billing.

These metrics are available through the relevant Google Cloud monitoring interfaces.

The repository does not currently provide a centralized monitoring dashboard for these infrastructure metrics.

## 14. Safe Restart and Shutdown

### 14.1 Restart an Individual Service

Example:

```bash
docker compose -f docker-compose.cloud.yml restart consumer
```

Restart only the affected service when possible.

### 14.2 Restart the Streaming Pipeline

Stop the producer:

```bash
docker compose -f docker-compose.cloud.yml stop producer
```

Inspect pending messages:

```bash
docker compose -f docker-compose.cloud.yml exec rabbitmq \
  rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged
```

Restart the consumer:

```bash
docker compose -f docker-compose.cloud.yml restart consumer
```

Verify that pending messages are being processed.

Resume the producer:

```bash
docker compose -f docker-compose.cloud.yml up -d producer
```

### 14.3 Stop the Entire Application

Stop the producer first:

```bash
docker compose -f docker-compose.cloud.yml stop producer
```

Allow the consumer to finish processing pending messages where possible.

Then stop the remaining services:

```bash
docker compose -f docker-compose.cloud.yml stop \
  consumer dashboard rabbitmq cloud-sql-proxy
```

Verify:

```bash
docker compose -f docker-compose.cloud.yml ps -a
```

### 14.4 Resume the Application

```bash
docker compose -f docker-compose.cloud.yml up -d
```

Repeat the daily operational checklist.

### 14.5 Data Protection

Routine restart and shutdown procedures must preserve:

- RabbitMQ persistent volume.
- PostgreSQL database.
- Historical observations.
- Station metadata.
- Environment configuration.

Never use volume deletion, queue purging or database deletion as routine recovery procedures.

## 15. Incident Reporting

Every significant incident should be documented.

### Incident Report Template

```text
Incident ID:
Date and time (UTC):
Reported by:
Severity:
Affected component:
Deployed Git commit:

Observed symptoms:

User or system impact:

Relevant logs and measurements:

Probable or confirmed root cause:

Recovery actions:

Recovery verification:

Data loss or missing observations:

Remaining risks:

Follow-up engineering tasks:

Incident status:
```

UTC stands for Coordinated Universal Time.

Do not include passwords, access tokens or private credentials in incident reports.

### 15.1 Recovery Verification

An incident should only be considered resolved after the relevant system behavior has been verified.

A running container alone is not sufficient evidence of recovery.

For streaming incidents, verify:

- New snapshots are published.
- Messages are consumed.
- Transactions commit.
- Queue backlog stabilizes.
- Database timestamps advance.
- Dashboard freshness improves.

## 16. Operational Responsibilities

The following responsibilities reflect the project team workstreams and provide a proposed operational ownership model.

| Member | Primary responsibility |
|---|---|
| M1 | Cloud deployment, producer, architecture, live pipeline integration and freshness |
| M2 | RabbitMQ reliability, consumer, live dashboard functionality and streaming tests |
| M3 | Historical ingestion, database security, data quality and cloud authentication |
| M4 | Historical analytics, database queries, aggregations and historical dashboard |

Operational incidents may involve multiple components.

Team members should collaborate when an incident crosses workstream boundaries.

Changes affecting shared infrastructure must be coordinated before execution.

## 17. Known Operational Limitations

| Limitation | Operational impact |
|---|---|
| No publisher confirmations | Broker acceptance is not explicitly confirmed |
| No bounded retries | Persistent failures may cause repeated attempts |
| No exponential backoff | Repeated failures may generate unnecessary load |
| No Dead Letter Queue | Invalid messages are not retained for investigation |
| No automated alerting | Failures require manual detection |
| No explicit database readiness check | Running proxy does not guarantee database availability |
| No automatic live-data backfill | Collection gaps may remain after outages |
| No automated deployment rollback | Recovery requires operator intervention |
| No implemented automatic retention policy | Snapshot storage continues growing |

These limitations describe the current Minimum Viable Product (MVP).

They must not be presented as already implemented capabilities.

### 17.1 Planned Reliability Improvements

The next reliability improvement phase should evaluate and implement:

1. RabbitMQ publisher confirmations.
2. Bounded retry policies.
3. Exponential backoff.
4. Dead Letter Queue configuration.
5. Failure and recovery tests.
6. Improved operational logging and monitoring.

Each improvement should be implemented through a separate reviewed Pull Request (PR).

## 18. Related Documentation

- [System Architecture](ARCHITECTURE.md)
- [Deployment Guide](DEPLOYMENT.md)
- [Data Contract](DATA_CONTRACT.md)
- [Historical Dashboard](HISTORICAL_DASHBOARD.md)
- [Team Workflow](TEAM_WORKFLOW.md)

Additional operational and testing documents will be linked when available.

---

Project: Paris Bike Flow

Document: Operational Runbook

Version: 1.0

Status: Current MVP operational documentation

Reference implementation: Git commit 37dbe3e
