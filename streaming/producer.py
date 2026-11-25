import json
import os
import time
from datetime import datetime, timezone

import pika
import requests
from dotenv import load_dotenv

UTC = timezone.utc  # noqa: UP017

# Vélib' API endpoint containing live availability for all stations
VELIB_STATUS_URL = (
    "https://velib-metropole-opendata.smovengo.cloud/"
    "opendata/Velib_Metropole/station_status.json"
)


def fetch_station_status():
    """Fetch one complete snapshot of Vélib' station availability."""

    # Request data with a 15-second timeout
    response = requests.get(VELIB_STATUS_URL, timeout=15)

    # Raise an error if the API request failed
    response.raise_for_status()

    # Convert the JSON response into a Python dictionary
    payload = response.json()

    # Extract the list of stations
    stations = payload["data"]["stations"]

    return stations



def create_snapshot(stations):
    """Create one timestamped snapshot containing all stations."""

    # Record when we collected this snapshot (UTC)
    observed_at = datetime.now(UTC).isoformat()

    # Package all station records into one message
    snapshot = {
        "observed_at": observed_at,
        "source": "live",
        "stations": stations,
    }

    return snapshot


def publish_snapshot(snapshot):
    """Publish one complete Vélib' snapshot to RabbitMQ."""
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

        channel.queue_declare(
            queue="velib_snapshots",
            durable=True,
        )

        message = json.dumps(snapshot).encode("utf-8")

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
        connection.close()


# if __name__ == "__main__":
#     stations = fetch_station_status()
#     snapshot = create_snapshot(stations)

#     print(f"Snapshot timestamp: {snapshot['observed_at']}")
#     print(f"Source: {snapshot['source']}")
#     print(f"Stations in snapshot: {len(snapshot['stations'])}")
#     print(f"First station: {snapshot['stations'][0]}")

#     message = json.dumps(snapshot).encode("utf-8")
#     print(f"RabbitMQ message size: {len(message):,} bytes")
#     publish_snapshot(snapshot)

if __name__ == "__main__":
    load_dotenv()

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

            except (requests.RequestException, ValueError, KeyError, pika.exceptions.AMQPError) as error:
                    print(f"Producer error: {error}", flush=True)

            time.sleep(interval)

    except KeyboardInterrupt:
        print("\nProducer stopped safely.")