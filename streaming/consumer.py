"""Read Vélib snapshots from RabbitMQ and insert them into PostgreSQL."""

import json
import os
from datetime import datetime, timezone

import pika
import psycopg
from dotenv import load_dotenv

UTC = timezone.utc  # noqa: UP017


QUEUE_NAME = "velib_snapshots"


INSERT_OBSERVATION = """
    INSERT INTO public.snapshots (
        src_ts,
        station_id,
        bikes,
        docks,
        mechanical,
        ebike,
        last_reported,
        is_installed,
        is_renting,
        is_returning
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (station_id, src_ts) DO NOTHING
"""


def prepare_observations(snapshot):
    """Build one database row per station for Cloud PostgreSQL."""
    timestamp = snapshot.get("collected_at") or snapshot["observed_at"]
    observed_at = datetime.fromisoformat(
        timestamp.replace("Z", "+00:00") # noqa: FURB162
    )

    if observed_at.tzinfo is None:
        raise ValueError("Snapshot timestamp must include a timezone")

    src_ts = int(observed_at.timestamp())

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

        rows.append(
            (
                src_ts,
                int(station["station_id"]),
                int(station["num_bikes_available"]),
                int(station["num_docks_available"]),
                mechanical,
                ebikes,
                int(last_reported) if last_reported is not None else None,
                (
                    int(station["is_installed"])
                    if station.get("is_installed") is not None
                    else None
                ),
                (
                    int(station["is_renting"])
                    if station.get("is_renting") is not None
                    else None
                ),
                (
                    int(station["is_returning"])
                    if station.get("is_returning") is not None
                    else None
                ),
            )
        )

    return rows


def handle_snapshot(channel, method, properties, body, db):
    try:
        snapshot = json.loads(body)
        rows = prepare_observations(snapshot)

    except (ValueError, KeyError, TypeError) as error:
        print(f"Invalid snapshot: {error}", flush=True)
        channel.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=False,
        )
        return

    try:
        with db.transaction(), db.cursor() as cursor:
            cursor.executemany(INSERT_OBSERVATION, rows)
            inserted = cursor.rowcount

    except psycopg.Error as error:
        print(f"Database error: {error}", flush=True)
        channel.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=True,
        )
        channel.stop_consuming()
        return

    # Acknowledge only after PostgreSQL commits.
    channel.basic_ack(delivery_tag=method.delivery_tag)

    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")

    print(
        f"[{now}] Inserted {inserted}/{len(rows)} observations "
        f"| duplicates={len(rows) - inserted}",
        flush=True,
    )


def get_postgres_config():
    """Select local or cloud PostgreSQL connection settings."""
    target = os.getenv("POSTGRES_TARGET", "local").lower()

    if target not in ("local", "cloud"):
        raise ValueError(f"Invalid POSTGRES_TARGET: {target}")

    prefix = "CLOUD_POSTGRES" if target == "cloud" else "POSTGRES"

    return {
        "host": os.environ[f"{prefix}_HOST"],
        "port": int(os.environ[f"{prefix}_PORT"]),
        "dbname": os.environ[f"{prefix}_DB"],
        "user": os.environ[f"{prefix}_USER"],
        "password": os.environ[f"{prefix}_PASSWORD"],
    }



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
        psycopg.connect(
            **get_postgres_config(),
            autocommit=True,
        ) as db,


        pika.BlockingConnection(rabbit_parameters) as rabbit,
    ):
        channel = rabbit.channel()
        channel.queue_declare(queue=QUEUE_NAME, durable=True)
        channel.basic_qos(prefetch_count=1)


        channel.basic_consume(
            queue=QUEUE_NAME,
            on_message_callback=lambda ch, method, properties, body: handle_snapshot(
                ch, method, properties, body, db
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
