"""BigQuery writer for Paris Bike Flow."""

import os

import requests
from google.cloud import bigquery

STATION_INFORMATION_URL = (
    "https://velib-metropole-opendata.smovengo.cloud/"
    "opendata/Velib_Metropole/station_information.json"
)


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


def write_snapshot(client, stations, rows):
    """Register missing stations and write prepared observations."""
    insert_missing_stations(client, stations)
    return merge_observations(client, rows)