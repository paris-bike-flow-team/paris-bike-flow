
import os

import psycopg
import requests
from dotenv import load_dotenv

STATION_INFO_URL = (
    "https://velib-metropole-opendata.smovengo.cloud"
    "/opendata/Velib_Metropole/station_information.json"
)


def load_stations():
    load_dotenv()

    # 1. Fetch station metadata from the Velib API
    response = requests.get(STATION_INFO_URL, timeout=30)
    response.raise_for_status()

    stations = response.json()["data"]["stations"]
    print(f"Fetched {len(stations)} stations")

    # 2. Connect to PostgreSQL
    with (
    psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    ) as conn,
    conn.cursor() as cur,
    ):
        for station in stations:
            cur.execute(
                    """
                    INSERT INTO stations (
                        station_id,
                        station_code,
                        name,
                        latitude,
                        longitude,
                        capacity
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (station_id)
                    DO UPDATE SET
                        station_code = EXCLUDED.station_code,
                        name = EXCLUDED.name,
                        latitude = EXCLUDED.latitude,
                        longitude = EXCLUDED.longitude,
                        capacity = EXCLUDED.capacity
                    """,
                    (
                        station["station_id"],
                        station.get("stationCode"),
                        station["name"],
                        station["lat"],
                        station["lon"],
                        station.get("capacity"),
                    ),
                )

    print(f"Successfully loaded {len(stations)} stations into PostgreSQL")


if __name__ == "__main__":
    load_stations()
