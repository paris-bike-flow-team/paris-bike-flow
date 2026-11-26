# Auth: Application Default Credentials (ADC) authenticate
# both Cloud SQL Connector and Google Secret Manager.
# Locally, ADC uses securely configured credentials.
# On GCP, ADC can use the VM's attached service account.
# The PostgreSQL password is retrieved from Secret Manager.

import io
from contextlib import contextmanager
from pathlib import Path

import polars as pl
from google.cloud import secretmanager
from google.cloud.sql.connector import Connector
from huggingface_hub import HfApi, hf_hub_download

# ------------- configuration -------------
PROJECT = "concise-voice-512811-s1"
REGION = "europe-north1"
INSTANCE = "velib-db"
DB = "velib"
HF_REPO = "angelosaadeh/velib"

SCHEMA_FILE = Path(__file__).parent / "database" / "schema.sql"



COLUMNS = [
    "src_ts", "station_id", "bikes", "docks", "mechanical", "ebike",
    "last_reported", "is_installed", "is_renting", "is_returning",
]

def get_db_password() -> str:
    """Fetch the database password from Secret Manager using ADC."""
    client = secretmanager.SecretManagerServiceClient()

    name = (
        f"projects/{PROJECT}/secrets/"
        "velib-db-password/versions/latest"
    )

    return client.access_secret_version(
        request={"name": name}
    ).payload.data.decode()


@contextmanager
def get_connection():
    """Connect to Cloud SQL using ADC and a Secret Manager password."""
    with (
        Connector() as connector,
        connector.connect(
            f"{PROJECT}:{REGION}:{INSTANCE}",
            "psycopg",
            user="postgres",
            password=get_db_password(),
            db=DB,
        ) as conn,
    ):
        yield conn


def download_snapshot_files():
    """List and download (cached) the daily snapshot parquet files."""
    api = HfApi()
    file_list = api.list_repo_files(HF_REPO, repo_type="dataset")
    parquet_files = sorted(
        f for f in file_list
        if f.startswith("snapshots/") and f.endswith(".parquet")
    )

    local_paths = [
        hf_hub_download(repo_id=HF_REPO, repo_type="dataset", filename=f)
        for f in parquet_files
    ]

    # fail loudly on any future layout change, instead of a cryptic scan error
    bad = [f for f in local_paths if set(pl.read_parquet_schema(f)) != set(COLUMNS)]
    if bad:
        raise ValueError(f"Schema mismatch in {len(bad)} file(s): {bad[:3]}")

    return local_paths


def apply_schema(conn):
    """Run schema.sql (idempotent: IF NOT EXISTS) before loading."""
    with conn.cursor() as cur:
        cur.execute(SCHEMA_FILE.read_text())
    conn.commit()


def copy_file(conn, path):
    """Bulk load one daily file while safely skipping duplicates."""
    df = pl.read_parquet(path).select(COLUMNS)
    buf = io.BytesIO()
    df.write_csv(buf)

    columns = ", ".join(COLUMNS)

    with conn.transaction(), conn.cursor() as cur:
        # Create a temporary staging table.
        cur.execute("""
            CREATE TEMP TABLE staging_snapshots
            (LIKE public.snapshots)
            ON COMMIT DROP
        """)

        # Bulk load data into the staging table.
        with cur.copy(
            f"COPY staging_snapshots ({columns}) "
            "FROM STDIN WITH (FORMAT csv, HEADER true)"
        ) as copy:
            copy.write(buf.getvalue())

        # Insert only new observations.
        cur.execute(f"""
            INSERT INTO public.snapshots ({columns})
            SELECT {columns}
            FROM staging_snapshots
            ON CONFLICT (station_id, src_ts) DO NOTHING
        """)

        inserted = cur.rowcount

    return inserted


def main():
    local_paths = download_snapshot_files()
    print(f"Ingesting {len(local_paths)} snapshot files from {HF_REPO}")

    with get_connection() as conn:
        apply_schema(conn)

        total_inserted = 0

        for i, path in enumerate(local_paths, 1):
            inserted = copy_file(conn, path)
            total_inserted += inserted

            print(
                f"[{i}/{len(local_paths)}] {path}: "
                f"{inserted:,} new rows inserted"
            )

        print(f"Total new rows inserted: {total_inserted:,}")


if __name__ == "__main__":
    main()
