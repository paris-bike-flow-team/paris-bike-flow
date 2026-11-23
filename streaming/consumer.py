import json
import os
from datetime import UTC, datetime

import pika
import psycopg
from dotenv import load_dotenv


def map_station(station, observed_at, source="live"):
    """Convert a Velib station into our PostgreSQL observation schema."""

    bike_types = {}

    for bike_type in station.get("num_bikes_available_types", []):
        bike_types.update(bike_type)

    last_reported = station.get("last_reported")

    return {
        "station_id": station["station_id"],
        "observed_at": observed_at,
        "last_reported_at": (
            datetime.fromtimestamp(last_reported, tz=UTC)
            if last_reported is not None
            else None
        ),
        "bikes_available": station["num_bikes_available"],
        "docks_available": station["num_docks_available"],
        "mechanical_available": bike_types.get("mechanical"),
        "ebikes_available": bike_types.get("ebike"),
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
        "source": source,
    }


def save_snapshot(conn, snapshot):
    """Save one Vélib' snapshot to PostgreSQL."""

    observed_at = datetime.fromisoformat(snapshot["observed_at"])
    source = snapshot.get("source", "live")

    query = """
        INSERT INTO station_observations (
            station_id,
            observed_at,
            last_reported_at,
            bikes_available,
            docks_available,
            mechanical_available,
            ebikes_available,
            is_installed,
            is_renting,
            is_returning,
            source
        )
        VALUES (
            %(station_id)s,
            %(observed_at)s,
            %(last_reported_at)s,
            %(bikes_available)s,
            %(docks_available)s,
            %(mechanical_available)s,
            %(ebikes_available)s,
            %(is_installed)s,
            %(is_renting)s,
            %(is_returning)s,
            %(source)s
        )
        ON CONFLICT (station_id, observed_at, source)
        DO NOTHING
    """

    with conn.cursor() as cur:
        for station in snapshot["stations"]:
            observation = map_station(station, observed_at, source)
            cur.execute(query, observation)

    conn.commit()


def process_message(ch, method, body):
    """Process one RabbitMQ message and save its observations."""
    try:
        snapshot = json.loads(body)

        with psycopg.connect(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=os.getenv("POSTGRES_PORT", "5432"),
            dbname=os.getenv("POSTGRES_DB"),
            user=os.getenv("POSTGRES_USER"),
            password=os.getenv("POSTGRES_PASSWORD"),
        ) as conn:
            save_snapshot(conn, snapshot)

        ch.basic_ack(delivery_tag=method.delivery_tag)
        print(f"Saved {len(snapshot['stations'])} observations")

    except (ValueError, KeyError, TypeError) as exc:
        print(f"Invalid snapshot: {exc}")
        ch.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=True,
        )
        ch.stop_consuming()

    except psycopg.Error as exc:
        print(f"Database error: {exc}")
        ch.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=True,
        )
        ch.stop_consuming()


def consume_snapshots():
    """Read RabbitMQ snapshots and save them to PostgreSQL."""
    load_dotenv()

    credentials = pika.PlainCredentials(
        os.getenv("RABBITMQ_USER", "guest"),
        os.getenv("RABBITMQ_PASSWORD", "guest"),
    )

    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            host=os.getenv("RABBITMQ_HOST", "localhost"),
            port=int(os.getenv("RABBITMQ_PORT", "5672")),
            credentials=credentials,
            heartbeat=600,
        )
    )

    channel = connection.channel()
    channel.queue_declare(queue="velib_snapshots", durable=True)
    channel.basic_qos(prefetch_count=1)

    def callback(ch, method, _properties, body):
        return process_message(ch, method, body)

    channel.basic_consume(
        queue="velib_snapshots",
        on_message_callback=callback,
        auto_ack=False,
    )

    print("Waiting for Vélib' snapshots...")
    channel.start_consuming()


if __name__ == "__main__":
    consume_snapshots()

