"""Read Vélib snapshots from RabbitMQ and insert them into BigQuery."""

import json
import os
from datetime import UTC, datetime

import pika
from dotenv import load_dotenv
from google.api_core.exceptions import GoogleAPIError
from google.cloud import bigquery

from database.bigquery_writer import write_snapshot

QUEUE_NAME = "velib_snapshots"


def prepare_observations(snapshot):
    """Build one database row per station."""
    timestamp = snapshot.get("collected_at") or snapshot["observed_at"]
    observed_at = datetime.fromisoformat(timestamp)

    rows = []

    for station in snapshot["stations"]:
        last_reported = station.get("last_reported")
        bike_types = station.get("num_bikes_available_types")

        mechanical = None
        ebikes = None

        if bike_types is not None:
            mechanical = 0
            ebikes = 0

            for bike_type in bike_types:
                mechanical += bike_type.get("mechanical", 0)
                ebikes += bike_type.get("ebike", 0)

        reported_at = (
            datetime.fromtimestamp(int(last_reported), tz=UTC)
            if last_reported is not None
            else None
        )

        rows.append(
            {
                "source": snapshot["source"],
                "station_id": int(station["station_id"]),
                "observed_at": observed_at.isoformat(),
                "last_reported_at": (
                    reported_at.isoformat()
                    if reported_at is not None
                    else None
                ),
                "bikes_available": int(station["num_bikes_available"]),
                "docks_available": int(station["num_docks_available"]),
                "mechanical_available": mechanical,
                "ebikes_available": ebikes,
                "is_installed": (
                    bool(station["is_installed"])
                    if station.get("is_installed") is not None
                    else None
                ),
                "is_renting": (
                    bool(station["is_renting"])
                    if station.get("is_renting") is not None
                    else None
                ),
                "is_returning": (
                    bool(station["is_returning"])
                    if station.get("is_returning") is not None
                    else None
                ),
            }
        )

    return rows



def handle_snapshot(channel, method, properties, body, client):
    """Process a RabbitMQ snapshot and store it in BigQuery."""
    started_at = datetime.now(UTC)

    try:
        snapshot = json.loads(body)
    except json.JSONDecodeError as error:
        print(
            f"[{started_at.isoformat()}] "
            f"status=failed | Invalid JSON message: {error}",
            flush=True,
        )
        channel.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=False,
        )
        return

    rows = prepare_observations(snapshot)

    try:
        inserted = write_snapshot(
            client,
            snapshot["stations"],
            rows,
        )

    except GoogleAPIError as error:
        print(
            f"[{started_at.isoformat()}] "
            f"status=failed | BigQuery error: {error}",
            flush=True,
        )
        channel.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=True,
        )
        channel.stop_consuming()
        return

    # Acknowledge only after successful BigQuery operations.
    channel.basic_ack(delivery_tag=method.delivery_tag)

    finished_at = datetime.now(UTC)
    duration = (finished_at - started_at).total_seconds()

    print(
        f"[{finished_at.isoformat()}] "
        f"status=success | "
        f"pipeline={snapshot['source']} | "
        f"read={len(rows)} | "
        f"written={inserted} | "
        f"duplicates={len(rows) - inserted} | "
        f"duration={duration:.2f}s",
        flush=True,
    )

   

def main():
    load_dotenv()

    rabbit_parameters = pika.ConnectionParameters(
        host=os.getenv("RABBITMQ_HOST", "localhost"),
        port=int(os.getenv("RABBITMQ_PORT", "5672")),
        credentials=pika.PlainCredentials(
            os.environ["RABBITMQ_USER"],
            os.environ["RABBITMQ_PASSWORD"],
        ),
    )

    with (
        bigquery.Client(
            project=os.environ["GCP_PROJECT_ID"],
            location=os.environ["BIGQUERY_LOCATION"],
        ) as client,
        pika.BlockingConnection(rabbit_parameters) as rabbit,
    ):
        channel = rabbit.channel()
        channel.queue_declare(queue=QUEUE_NAME, durable=True)
        channel.basic_qos(prefetch_count=1)

        channel.basic_consume(
            queue=QUEUE_NAME,
            on_message_callback=lambda ch, method, properties, body: handle_snapshot(
                ch, method, properties, body, client
            ),
            auto_ack=False,
        )

        print(f"Waiting for messages in {QUEUE_NAME}", flush=True)

        try:
            channel.start_consuming()
        except KeyboardInterrupt:
            channel.stop_consuming()



        
if __name__ == "__main__":
    main()