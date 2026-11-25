# ingest.py
# Ingests Velib parquet snapshots into Cloud SQL PostgreSQL.
#
# Auth: the service-account JSON key opens the Cloud SQL Connector tunnel
# in-process (no proxy needed); the PostgreSQL login is a normal
# postgres user + password.
#
# Loads file by file: each day's parquet is its own COPY + commit, so a
# ~59M-row backfill shows progress, uses bounded memory, and can resume
# after an interruption instead of restarting from zero.
#
# Install dependencies: pip install -r requirements.txt
import io
import os
from pathlib import Path

import polars as pl
from google.cloud.sql.connector import Connector
from google.oauth2 import service_account
from huggingface_hub import HfApi, hf_hub_download
from google.cloud import secretmanager

# ------------- configuration -------------
KEY_PATH = "key.json"     # the JSON key you generated
PROJECT = "concise-voice-512811-s1"
REGION = "europe-north1"
INSTANCE = "velib-db"
DB = "velib"
HF_REPO = "angelosaadeh/velib"
SCHEMA_FILE = Path(__file__).parent / "schema.sql"

COLUMNS = [
    "src_ts", "station_id", "bikes", "docks", "mechanical", "ebike",
    "last_reported", "is_installed", "is_renting", "is_returning",
]

def get_db_password() -> str:
    """Fetch the DB password from Secret Manager (SA's own access)."""
    client = secretmanager.SecretManagerServiceClient()
    name = "projects/concise-voice-512811-s1/secrets/velib-db-password/versions/latest"
    return client.access_secret_version(request={"name": name}).payload.data.decode()


def get_connection():
    """Cloud SQL connection via the in-process Connector tunnel.

    The SA key authenticates the tunnel; postgres/password finishes the
    database login. (Passwordless alternative: create an IAM
    service-account DB user on the instance and connect with
    enable_iam_auth=True — not used in this project.)
    """
    creds = service_account.Credentials.from_service_account_file(KEY_PATH)
    connector = Connector(credentials=creds)
    return connector.connect(
        f"{PROJECT}:{REGION}:{INSTANCE}",
        "psycopg",
        user="postgres",
        password=get_db_password(),
        db=DB,
    )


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

    conn = get_connection()
    try:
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

    finally:
        conn.close()


if __name__ == "__main__":
    main()
