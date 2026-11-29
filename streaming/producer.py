
"""Collect live Vélib' station availability and publish snapshots to RabbitMQ.

The producer polls the Smovengo API at a configurable interval and publishes
one complete station snapshot per message.

Database persistence is handled independently by the streaming consumer.

Delivery limitations:
    The queue is durable and messages are persistent, but publisher
    confirmations are not enabled. Successful publication does not
    guarantee that the message has been durably accepted by the broker.

Related architecture decisions:
    ADR-001: Separate streaming and batch ingestion.
    ADR-002: RabbitMQ delivery semantics.
    ADR-009: Cloud deployment.
"""

import json
import os
import time
from datetime import datetime, timezone

import pika
import requests
from dotenv import load_dotenv

UTC = timezone.utc  # noqa: UP017

# Public Smovengo endpoint providing live station availability.
VELIB_STATUS_URL = (
    "https://velib-metropole-opendata.smovengo.cloud/"
    "opendata/Velib_Metropole/station_status.json"
)


def fetch_station_status():
    """Retrieve one complete snapshot of Vélib' station availability.

    Returns:
        list: Station availability records from the API response.

    Raises:
        requests.RequestException: If the HTTP request fails.
        ValueError: If the response cannot be decoded as JSON.
        KeyError: If expected response fields are missing.

    The request timeout prevents indefinite waits for an API response.
    """
    response = requests.get(VELIB_STATUS_URL, timeout=15)
    response.raise_for_status()

    payload = response.json()
    stations = payload["data"]["stations"]

    return stations


def create_snapshot(stations):
    """Package station observations into a timestamped message.

    Args:
        stations (list): Station availability records returned by the API.

    Returns:
        dict: Snapshot containing the collection timestamp and station records.

    The observed_at timestamp represents producer-side collection time,
    not the original station-reported timestamp.

    All observations in one message share the same collection timestamp.
    """
    observed_at = datetime.now(UTC).isoformat()

    snapshot = {
        "observed_at": observed_at,
        "stations": stations,
    }

    return snapshot


def publish_snapshot(snapshot):
    """Publish one complete station snapshot to RabbitMQ.

    Args:
        snapshot (dict): Timestamped collection of station observations.

    Raises:
        KeyError: If required RabbitMQ credentials are missing.
        ValueError: If the configured RabbitMQ port is invalid.
        pika.exceptions.AMQPError: If broker communication fails.

    A new broker connection is established for each publication and
    closed after the operation.

    Durable queues and persistent messages improve broker-side recovery,
    but publisher confirmations are not currently enabled.
    """
    load_dotenv()

    credentials = pika.PlainCredentials(
        os.environ["RABBITMQ_USER"],
        os.environ["RABBITMQ_PASSWORD"],
    )

    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            host=os.getenv("RABBITMQ_HOST", "localhost"),
            port=int(os.getenv("RABBITMQ_PORT", "5672")),
            credentials=credentials,
        )
    )

    try:
        channel = connection.channel()

        # A durable queue can survive normal broker restarts when
        # RabbitMQ's underlying persistent storage is preserved.
        channel.queue_declare(
            queue="velib_snapshots",
            durable=True,
        )

        # Serialize the snapshot as UTF-8 JSON for AMQP message transport.
        message = json.dumps(snapshot).encode("utf-8")

        # The default exchange routes messages using the queue name.
        # Delivery mode 2 marks the message as persistent.
        channel.basic_publish(
            exchange="",
            routing_key="velib_snapshots",
            body=message,
            properties=pika.BasicProperties(
                delivery_mode=2,
            ),
        )

        print(f"Published snapshot: {len(snapshot['stations'])} stations")

    finally:
        # Release the broker connection even if publication fails.
        connection.close()


if __name__ == "__main__":
    load_dotenv()

    # The polling interval is configurable without rebuilding the image.
    interval = int(os.getenv("STREAMING_INTERVAL_SECONDS", "60"))

    print(f"Starting Paris Bike Flow producer (every {interval} seconds)")

    try:
        while True:
            try:
                stations = fetch_station_status()
                snapshot = create_snapshot(stations)

                publish_snapshot(snapshot)

                print(
                    f"Snapshot timestamp: {snapshot['observed_at']}",
                    flush=True,
                )

            except (
                requests.RequestException,
                ValueError,
                KeyError,
                pika.exceptions.AMQPError,
            ) as error:
                # Log handled failures and continue with the next polling
                # cycle. Failed snapshots are not explicitly retried.
                print(f"Producer error: {error}", flush=True)

            # The interval begins after processing finishes, so the
            # effective polling period includes request and publishing time.
            time.sleep(interval)

    except KeyboardInterrupt:
        print("\nProducer stopped safely.")
