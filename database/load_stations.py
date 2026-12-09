from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv

from streaming.consumer import get_postgres_config

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = PROJECT_ROOT / "tests/data_exploration/data/stations.csv"


def prepare_stations():
    df = pd.read_csv(
        CSV_PATH,
        dtype={"station_code": str},
    )

    df = df.rename(
        columns={
            "lat": "latitude",
            "lon": "longitude",
            "capacity_official": "capacity",
        }
    )

    columns = [
        "station_id",
        "station_code",
        "name",
        "latitude",
        "longitude",
        "capacity",
        "observed_capacity",
    ]

    return list(df[columns].itertuples(index=False, name=None))


def load_stations():
    load_dotenv(PROJECT_ROOT / ".env")
    records = prepare_stations()

    query = """
        INSERT INTO public.stations (
            station_id,
            station_code,
            name,
            latitude,
            longitude,
            capacity,
            observed_capacity
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (station_id)
        DO UPDATE SET
            station_code = EXCLUDED.station_code,
            name = EXCLUDED.name,
            latitude = EXCLUDED.latitude,
            longitude = EXCLUDED.longitude,
            capacity = EXCLUDED.capacity,
            observed_capacity = EXCLUDED.observed_capacity;
    """

    with psycopg.connect(**get_postgres_config()) as conn, conn.cursor() as cursor:
        cursor.executemany(query, records)

    print(f"Successfully processed {len(records)} stations.")


if __name__ == "__main__":
    load_stations()
