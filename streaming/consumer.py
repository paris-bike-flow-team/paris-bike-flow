"""Read Vélib snapshots from RabbitMQ and insert them into BigQuery."""

import json
import os
from datetime import UTC, datetime

import pika
import requests
from dotenv import load_dotenv
from google.api_core.exceptions import GoogleAPIError
from google.cloud import bigquery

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

def get_table_id(table_name):
    """Build a fully qualified BigQuery table ID."""
    project = os.environ["GCP_PROJECT_ID"]
    dataset = os.environ["BIGQUERY_DATASET"]

    return f"{project}.{dataset}.{table_name}"


def insert_missing_stations(client, stations):
    """Load metadata for station IDs missing from BigQuery."""
    station_ids = {int(station["station_id"]) for station in stations}

    if not station_ids:
        return

    table_id = get_table_id("stations")

    query = f"""
        SELECT station_id
        FROM `{table_id}`
        WHERE station_id IN UNNEST(@station_ids)
    """

    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ArrayQueryParameter(
                "station_ids", "INT64", sorted(station_ids)
            )
        ]
    )

    existing_ids = {
        row.station_id
        for row in client.query(
            query, job_config=job_config
        ).result()
    }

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
            f"Station IDs missing from the Vélib catalog: "
            f"{sorted(unknown_ids)}"
        )

    rows = []

    for station_id in sorted(missing_ids):
        station = metadata_by_id[station_id]

        rows.append(
            {
                "station_id": station_id,
                "station_code": station.get(
                    "stationCode", station.get("station_code")
                ),
                "name": station["name"],
                "latitude": station["lat"],
                "longitude": station["lon"],
                "capacity": station.get("capacity"),
            }
        )

    merge_stations(client, rows)


def merge_stations(client, rows):
    """Insert station metadata without duplicating existing stations."""
    if not rows:
        return

    table_id = get_table_id("stations")

    query = f"""
        MERGE `{table_id}` AS target
        USING UNNEST(@rows) AS source
        ON target.station_id = source.station_id

        WHEN NOT MATCHED THEN
            INSERT (
                station_id,
                station_code,
                name,
                latitude,
                longitude,
                capacity
            )
            VALUES (
                source.station_id,
                source.station_code,
                source.name,
                source.latitude,
                source.longitude,
                source.capacity
            )
    """

    fields = {
        "station_id": "INT64",
        "station_code": "STRING",
        "name": "STRING",
        "latitude": "FLOAT64",
        "longitude": "FLOAT64",
        "capacity": "INT64",
    }

    parameters = [
        bigquery.StructQueryParameter(
            None,
            *[
                bigquery.ScalarQueryParameter(
                    name, field_type, row[name]
                )
                for name, field_type in fields.items()
            ],
        )
        for row in rows
    ]

    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ArrayQueryParameter(
                "rows", "STRUCT", parameters
            )
        ]
    )

    client.query(query, job_config=job_config).result()


def merge_observations(client, rows):
    """Insert observations without duplicating existing records."""
    if not rows:
        return 0

    table_id = get_table_id("station_observations")

    query = f"""
        MERGE `{table_id}` AS target
        USING (
            SELECT *
            FROM UNNEST(@rows)
            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY station_id, observed_at, source
                ORDER BY last_reported_at DESC
            ) = 1
        ) AS source
        ON target.station_id = source.station_id
        AND target.observed_at = source.observed_at
        AND target.source = source.source

        WHEN NOT MATCHED THEN
            INSERT (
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
                source.station_id,
                source.observed_at,
                source.last_reported_at,
                source.bikes_available,
                source.docks_available,
                source.mechanical_available,
                source.ebikes_available,
                source.is_installed,
                source.is_renting,
                source.is_returning,
                source.source
            )
    """

    fields = {
        "station_id": "INT64",
        "observed_at": "TIMESTAMP",
        "last_reported_at": "TIMESTAMP",
        "bikes_available": "INT64",
        "docks_available": "INT64",
        "mechanical_available": "INT64",
        "ebikes_available": "INT64",
        "is_installed": "BOOL",
        "is_renting": "BOOL",
        "is_returning": "BOOL",
        "source": "STRING",
    }

    parameters = [
        bigquery.StructQueryParameter(
            None,
            *[
                bigquery.ScalarQueryParameter(
                    name, field_type, row[name]
                )
                for name, field_type in fields.items()
            ],
        )
        for row in rows
    ]

    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ArrayQueryParameter(
                "rows", "STRUCT", parameters
            )
        ]
    )

    job = client.query(query, job_config=job_config)
    job.result()

    return job.num_dml_affected_rows or 0


def handle_snapshot(channel, method, properties, body, client):
    """Process a RabbitMQ snapshot and store it in BigQuery."""
    try:
        snapshot = json.loads(body)
    except json.JSONDecodeError as error:
        print(f"Invalid JSON message: {error}", flush=True)
        channel.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=False,
        )
        return

    rows = prepare_observations(snapshot)

    try:
        insert_missing_stations(client, snapshot["stations"])
        inserted = merge_observations(client, rows)

    except GoogleAPIError as error:
        print(f"BigQuery error: {error}", flush=True)
        channel.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=True,
        )
        channel.stop_consuming()
        return

    # Acknowledge only after successful BigQuery operations.
    channel.basic_ack(delivery_tag=method.delivery_tag)

    print(
        f"Inserted {inserted}/{len(rows)} observations",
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