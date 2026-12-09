
# ADR-002: RabbitMQ Snapshot Messaging and Delivery Semantics

## Metadata

- Decision status: Accepted
- Implementation status: Partially implemented
- Decision period: November 2026
- Decision owners: Paris Bike Flow team
- Related ADRs: ADR-001, ADR-008, ADR-009

## Context

Paris Bike Flow collects live Vélib' station availability
approximately every 60 seconds.

The reference dataset contains approximately 1,526 stations.

The streaming pipeline must:

- Collect station observations regularly.
- Decouple data collection from database ingestion.
- Buffer messages during temporary processing interruptions.
- Prevent duplicate database observations.
- Preserve data integrity during database failures.
- Support independent producer and consumer development.
- Provide understandable failure-handling mechanisms.

A direct connection between the producer and PostgreSQL
would tightly couple data collection and database availability.

## Decision

Use RabbitMQ as an asynchronous message broker between
the live producer and PostgreSQL consumer.

The selected design includes:

- One message per complete station snapshot.
- JSON message serialization.
- A durable RabbitMQ queue.
- Persistent messages.
- Manual message acknowledgments.
- At-least-once processing semantics for accepted,
  valid messages under recoverable failures.
- Idempotent PostgreSQL insertion.
- Transactional snapshot processing.
- Consumer prefetch count of one.

JSON stands for JavaScript Object Notation.

## Message Architecture

```mermaid
flowchart LR
    A["Smovengo API"] --> B["Python Producer"]
    B -->|"Complete JSON snapshot"| C["RabbitMQ"]
    C -->|"Message delivery"| D["Python Consumer"]
    D -->|"Database transaction"| E[("PostgreSQL")]
    D -->|"ACK after commit"| C
```

ACK stands for Acknowledgment.

The RabbitMQ queue is named:

`velib_snapshots`

## Message Granularity

### Selected Approach: One Message per Snapshot

Each producer iteration creates one message containing:

- Observation timestamp.
- List of station observations.

Illustrative message:

```json
{
  "observed_at": "2026-11-26T12:00:00+00:00",
  "stations": [
    {
      "station_id": 12345,
      "num_bikes_available": 8,
      "num_docks_available": 12,
      "num_bikes_available_types": [
        {
          "mechanical": 5
        },
        {
          "ebike": 3
        }
      ]
    }
  ]
}
```

The example contains one station for readability.

A normal production snapshot contains all station records
returned by the source API.

The consumer accepts `collected_at` or `observed_at`
as the observation timestamp.

The timestamp must include timezone information.

## Alternatives Considered

### Alternative 1: Direct PostgreSQL Insertion

The producer retrieves station data and writes directly
to PostgreSQL.

Advantages:

- Fewer infrastructure components.
- Simpler deployment.
- Lower operational complexity.

Disadvantages:

- Tight coupling between collection and storage.
- No independent message buffer.
- Database failures directly interrupt ingestion.
- Less flexibility for independent consumer development.

### Alternative 2: One RabbitMQ Message per Station

Publish every station observation as an individual message.

Advantages:

- Fine-grained processing.
- Independent station-level retries.
- Greater flexibility for parallel consumers.

Disadvantages:

- Significantly more messages.
- Additional serialization and messaging overhead.
- More complex snapshot completeness tracking.
- More acknowledgment operations.

At the reference station count and one collection per minute,
this approach would produce approximately 2.2 million
messages per day.

### Alternative 3: One RabbitMQ Message per Snapshot

Publish all observations from one collection as a single message.

Advantages:

- Lower message volume.
- Common observation timestamp.
- Natural transaction boundary.
- Simpler producer and consumer implementation.
- Easier snapshot-level monitoring.

Disadvantages:

- Larger individual messages.
- One invalid observation can cause snapshot rejection.
- Failed snapshots require snapshot-level recovery.
- Less granular parallel processing.

Selected alternative: Alternative 3.

### Alternative 4: Apache Kafka

Use a distributed event-streaming platform.

Advantages:

- Configurable event retention.
- Event replay capabilities.
- Partition-based scalability.
- Support for multiple independent consumers.

Disadvantages:

- Additional operational complexity.
- Greater infrastructure requirements.
- More configuration and development effort.

Kafka may become appropriate if future requirements
include high-throughput event streaming, long-term event
retention or multiple independent consumer groups.

It was not selected for the current MVP.

MVP stands for Minimum Viable Product.

## Rationale

RabbitMQ provides an appropriate balance between
asynchronous processing, operational simplicity
and reliability for the current project requirements.

Snapshot-level messages reduce messaging overhead
and preserve a common collection timestamp.

The selected architecture supports independent
producer and consumer development without introducing
a larger distributed streaming platform.

At the current collection frequency, a single consumer
and snapshot-level transaction provide a reasonable
starting point.

Actual throughput must be evaluated through measurements.

## Delivery Semantics

### At-Most-Once Delivery

A message may be processed once or not at all.

Advantages:

- Simple processing.
- No duplicate processing caused by redelivery.

Disadvantages:

- Messages may be lost during failures.

This approach does not meet the project's
recoverable processing requirements.

### At-Least-Once Delivery

A message may be delivered and processed more than once.

Advantages:

- Supports redelivery after recoverable failures.
- Reduces the risk of losing accepted messages.

Disadvantages:

- Duplicate processing is possible.
- Consumers must handle repeated messages safely.

This is the selected processing model.

### Exactly-Once Processing

Each logical observation produces its intended effect
exactly once.

Achieving an end-to-end exactly-once guarantee across
an external API, message broker and database requires
additional coordination and reliability mechanisms.

The current implementation does not provide an
end-to-end exactly-once delivery guarantee.

Instead, it combines message redelivery with
idempotent database insertion.

## Successful Processing Sequence

```mermaid
sequenceDiagram
    participant P as Producer
    participant R as RabbitMQ
    participant C as Consumer
    participant DB as PostgreSQL

    P->>R: Publish snapshot
    R->>C: Deliver snapshot
    C->>C: Parse and prepare observations
    C->>DB: Begin transaction
    C->>DB: Insert observations
    DB-->>C: Commit successful
    C->>R: ACK message
```

The consumer acknowledges the message only after
the PostgreSQL transaction has committed.

This prevents a message from being acknowledged
before its observations have been successfully stored.

## Failure Handling

### Database Failure

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Consumer
    participant DB as PostgreSQL

    R->>C: Deliver snapshot
    C->>DB: Begin transaction
    C->>DB: Insert observations
    DB-->>C: Database error
    C->>DB: Transaction rollback
    C->>R: NACK with requeue=true
    C->>C: Stop consuming
    Note over R,C: Consumer must reconnect
    R->>C: Redeliver after recovery
```

NACK stands for Negative Acknowledgment.

When a handled PostgreSQL error occurs:

1. The transaction is rolled back.
2. The message is negatively acknowledged.
3. RabbitMQ is instructed to requeue the message.
4. The consumer stops consuming.
5. Docker restart policy may restart the consumer.

This allows the snapshot to be processed again
after database connectivity has recovered.

### Consumer Failure After Database Commit

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Consumer
    participant DB as PostgreSQL

    R->>C: Deliver snapshot
    C->>DB: Insert observations
    DB-->>C: Commit successful
    Note over C: Consumer fails before ACK
    R->>C: Redeliver snapshot after reconnection
    C->>DB: Attempt same inserts
    DB-->>C: Existing observations ignored
    C->>R: ACK message
```

This scenario demonstrates why manual acknowledgments
alone are insufficient.

Database insertion must also be idempotent.

### Invalid Messages

If snapshot parsing or preparation raises a handled
validation error, the consumer:

- Logs the error.
- Negatively acknowledges the message.
- Sets requeue to false.

The current configuration does not provide a
Dead Letter Queue (DLQ).

Rejected messages are therefore not retained in
a dedicated recovery queue.

## Idempotency

Idempotency means that repeating an operation does not
produce additional unintended effects.

Each station observation is identified by the combination:

- station_id
- src_ts

The PostgreSQL schema enforces uniqueness:

```sql
UNIQUE (station_id, src_ts)
```

The consumer uses:

```sql
ON CONFLICT (station_id, src_ts) DO NOTHING
```

If RabbitMQ redelivers an already committed snapshot,
existing observations are ignored.

Example:

| Processing attempt | Inserted | Duplicates |
|---|---:|---:|
| First delivery | 1526 | 0 |
| Second delivery | 0 | 1526 |
| Third delivery | 0 | 1526 |

These are illustrative results for a complete
previously committed snapshot.

Idempotency applies to the database observation key.

It does not guarantee that two records with the same
key contain identical values.

Conflicting values are not automatically reconciled
by the current insertion strategy.

## Message Persistence

The RabbitMQ queue is declared with:

```python
channel.queue_declare(
    queue="velib_snapshots",
    durable=True,
)
```

Messages are published with:

```python
properties=pika.BasicProperties(
    delivery_mode=2,
)
```

A durable queue is intended to survive broker restarts.

Persistent messages are intended to survive broker
restarts when correctly stored in a durable queue.

RabbitMQ also uses a persistent Docker volume.

These mechanisms improve message durability.

However, publisher confirmations are not implemented.

The producer cannot explicitly verify that RabbitMQ
has durably accepted every published message.

Durability must therefore not be presented as
a complete guarantee against message loss.

## Consumer Flow Control

The consumer configures:

```python
channel.basic_qos(prefetch_count=1)
```

QoS stands for Quality of Service.

This limits the consumer to one unacknowledged
message at a time.

Advantages:

- Limits outstanding consumer work.
- Simplifies snapshot processing.
- Reduces the number of messages affected
  by a consumer failure.

Disadvantages:

- Limits processing concurrency.
- May restrict throughput as data volume grows.

Prefetch does not limit the total queue size.

If the producer publishes faster than the consumer
processes messages, the queue can continue growing.

## Positive Consequences

- Independent producer and consumer lifecycles.
- Asynchronous data processing.
- Message buffering.
- Transactional snapshot insertion.
- Duplicate prevention at the database level.
- Recovery through message redelivery.
- Reduced messaging overhead.
- Improved separation of responsibilities.
- Straightforward operational monitoring.

## Negative Consequences

- Additional infrastructure to operate.
- Possible duplicate message delivery.
- Potentially growing queue backlog.
- Snapshot-level rather than station-level recovery.
- Invalid snapshots may be discarded.
- No confirmed publisher-side delivery.
- Persistent database errors may cause restart cycles.
- No automatic recovery of observations missed
  during source API or producer outages.

## Implementation

| Component | Implementation |
|---|---|
| Producer | streaming/producer.py |
| Consumer | streaming/consumer.py |
| Database uniqueness | database/schema.sql |
| Consumer tests | tests/test_consumer.py |
| Local broker configuration | docker-compose.yml |
| Cloud broker configuration | docker-compose.cloud.yml |
| Message queue | velib_snapshots |
| Message serialization | JSON encoded as UTF-8 |
| Consumer acknowledgment | Manual |
| Consumer prefetch | 1 |
| Queue durability | Enabled |
| Message persistence | Enabled |
| Publisher confirmations | Not implemented |
| Dead Letter Queue | Not implemented |
| Bounded retries | Not implemented |
| Exponential backoff | Not implemented |

## Validation

The following scenarios should be verified through
automated tests or controlled integration tests.

| Scenario | Expected result |
|---|---|
| Valid snapshot | Observations inserted and message acknowledged |
| Duplicate snapshot | Existing observations ignored |
| Invalid JSON | Message rejected without requeue |
| Invalid observation | Handled validation error and snapshot rejection |
| Database transaction failure | Rollback and message requeue |
| Consumer failure before acknowledgment | Message eligible for redelivery |
| Broker restart | Persisted messages recover where durability conditions are met |
| Temporary database outage | Processing resumes after recovery |
| Sustained queue backlog | Backlog detected through broker metrics |

The table defines expected validation scenarios.

It does not claim that every scenario has already
passed an automated integration test.

## Future Considerations

### Publisher Confirmations

Enable RabbitMQ publisher confirmations to explicitly
verify broker acceptance of published messages.

### Bounded Retries

Introduce a maximum retry count to prevent indefinite
processing of repeatedly failing messages.

### Exponential Backoff

Increase the delay between repeated attempts to reduce
pressure on unavailable infrastructure.

### Dead Letter Queue

Route rejected or repeatedly failing messages into
a dedicated queue for investigation and controlled recovery.

### Improved Observability

Monitor:

- Published message count.
- Consumed message count.
- Failed message count.
- Duplicate observation count.
- Queue depth.
- Processing latency.
- Retry count.
- Consumer restart count.

### Horizontal Scaling

Evaluate additional consumers if measured throughput
becomes insufficient.

Additional consumers may introduce out-of-order
snapshot processing and greater database contention.

These consequences must be evaluated before scaling.

The planned reliability improvements require separate
implementation, testing and team review.

## References

- [System Architecture](../ARCHITECTURE.md)
- [Operational Runbook](../RUNBOOK.md)
- [Data Contract](../DATA_CONTRACT.md)
- [ADR-001: Separate Streaming and Batch](001-separate-streaming-and-batch.md)
- [ADR-008: Unified PostgreSQL Storage](008-unified-postgresql-storage.md)
- RabbitMQ documentation: https://www.rabbitmq.com/docs/confirms
- RabbitMQ reliability guide: https://www.rabbitmq.com/docs/reliability

---

Reference implementation: Git commit 37dbe3e
