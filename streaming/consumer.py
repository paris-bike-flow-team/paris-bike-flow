"""Read Vélib snapshots from RabbitMQ and insert them into PostgreSQL."""

import json
import os
# before
# from datetime import UTC, datetime

# after
from datetime import datetime, timezone

UTC = timezone.utc

import pika
import psycopg
import requests
from dotenv import load_dotenv

QUEUE_NAME = "velib_snapshots"
STATION_INFORMATION_URL = (
    "https://velib-metropole-opendata.smovengo.cloud/"
    "opendata/Velib_Metropole/station_information.json"
)

INSERT_STATION = """
    INSERT INTO stations (
        station_id, station_code, name, latitude, longitude, capacity
    )
    VALUES (%s, %s, %s, %s, %s, %s)
    ON CONFLICT (station_id) DO NOTHING
"""

INSERT_OBSERVATION = """
    INSERT INTO station_observations (
        source, station_id, observed_at, last_reported_at,
        bikes_available, docks_available,
        mechanical_available, ebikes_available,
        is_installed, is_renting, is_returning
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT ON CONSTRAINT unique_station_observation DO NOTHING
"""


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
            (
                snapshot["source"],
                int(station["station_id"]),
                observed_at,
                reported_at,
                int(station["num_bikes_available"]),
                int(station["num_docks_available"]),
                mechanical,
                ebikes,
                (
                    bool(station["is_installed"])
                    if station.get("is_installed") is not None
                    else None
                ),
                (
                    bool(station["is_renting"])
                    if station.get("is_renting") is not None
                    else None
                ),
                (
                    bool(station["is_returning"])
                    if station.get("is_returning") is not None
                    else None
                ),
            )
        )

    return rows


def insert_missing_stations(cursor, stations):
    """Load metadata for station IDs that are missing from PostgreSQL."""
    station_ids = {int(station["station_id"]) for station in stations}
    if not station_ids:
        return

    cursor.execute(
        "SELECT station_id FROM stations WHERE station_id = ANY(%s)",
        (list(station_ids),),
    )
    existing_ids = {station_id for (station_id,) in cursor.fetchall()}
    missing_ids = station_ids - existing_ids

    if not missing_ids:
        return

    response = requests.get(STATION_INFORMATION_URL, timeout=15)
    response.raise_for_status()
    metadata_by_id = {
        int(station["station_id"]): station
        for station in response.json()["data"]["stations"]
    }

    unknown_ids = missing_ids - metadata_by_id.keys()
    if unknown_ids:
        raise ValueError(
            f"Station IDs missing from the Vélib catalog: {sorted(unknown_ids)}"
        )

    rows = []
    for station_id in sorted(missing_ids):
        station = metadata_by_id[station_id]
        rows.append(
            (
                station_id,
                station.get("stationCode", station.get("station_code")),
                station["name"],
                station["lat"],
                station["lon"],
                station.get("capacity"),
            )
        )

    cursor.executemany(INSERT_STATION, rows)



def handle_snapshot(channel, method, properties, body, db):
    started_at = datetime.now(UTC)

    try:
        snapshot = json.loads(body)
    except json.JSONDecodeError as error:
        print(f"Invalid JSON message: {error}", flush=True)
        log_failed_run(db, started_at, f"invalid_json: {error}")
        channel.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=False,
        )
        return

    rows = prepare_observations(snapshot)

    try:
        with db.transaction(), db.cursor() as cursor:
            insert_missing_stations(cursor, snapshot["stations"])
            cursor.executemany(INSERT_OBSERVATION, rows)
            inserted = cursor.rowcount

            # Same transaction as the data: both are saved, or neither.
            record_run(
                cursor,
                started_at=started_at,
                status="success",
                pipeline=snapshot["source"],
                read=len(rows),
                written=inserted,
                duplicate=len(rows) - inserted,
            )

    except psycopg.Error as error:
        print(f"Database error: {error}", flush=True)
        log_failed_run(db, started_at, f"snapshot {snapshot['observed_at']}: {error}")
        channel.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=True,
        )
        channel.stop_consuming()
        return

    
    # Acknowledge the message only after PostgreSQL commits.
    channel.basic_ack(delivery_tag=method.delivery_tag)
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    print(
        f"[{now}] Inserted {inserted}/{len(rows)} observations "
        f"| run logged: status=success, "
        f"duplicates={len(rows) - inserted}",
        flush=True,
    )

def record_run(cursor, *, started_at, status, pipeline="live",
               read=0, written=0, invalid=0, duplicate=0, error=None):
    """Write one finished run into ingestion_runs."""
    cursor.execute(
        """
        INSERT INTO ingestion_runs (
            pipeline, started_at, finished_at, status,
            records_read, records_written, records_invalid,
            records_duplicate, error_message
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (pipeline, started_at, datetime.now(UTC), status,
         read, written, invalid, duplicate, error),
    )


def log_failed_run(db, started_at, error):
    """Best effort: a failure to log must never crash the consumer."""
    try:
        with db.transaction(), db.cursor() as cursor:
            record_run(cursor, started_at=started_at,
                       status="failed", error=str(error))
        print(f"Run logged: status=failed, error={error}", flush=True)
    except psycopg.Error as log_error:
        print(f"Could not record failed run: {log_error}", flush=True)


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
            host=os.environ["POSTGRES_HOST"],
            port=int(os.environ["POSTGRES_PORT"]),
            dbname=os.environ["POSTGRES_DB"],
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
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