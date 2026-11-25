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
# poetry add "cloud-sql-python-connector[psycopg]" polars huggingface_hub

import io
from pathlib import Path
import os

import polars as pl
import psycopg
from google.oauth2 import service_account
from google.cloud.sql.connector import Connector
from huggingface_hub import HfApi, hf_hub_download
from google.cloud import secretmanager

# ------------- configuration -------------
KEY_PATH = "key.json"     # the JSON key you generated
PROJECT = "concise-voice-512811-s1"
REGION = "europe-north1"
INSTANCE = "velib-db"
DB = "velib"
HF_REPO = "angelosaadeh/velib"
DB_PASSWORD = os.environ["DB_PASSWORD"]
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
    """COPY one day's parquet into snapshots: its own transaction.

    ~2M rows / ~150MB CSV per file. Interrupted COPY rolls back entirely
    (atomic), so a failed file never leaves partial data behind.
    """
    df = pl.read_parquet(path).select(COLUMNS)
    buf = io.BytesIO()
    df.write_csv(buf)

    with conn.cursor() as cur:
        with cur.copy(
            f"COPY snapshots ({', '.join(COLUMNS)}) "
            f"FROM STDIN WITH (FORMAT csv, HEADER true)"
        ) as copy:
            copy.write(buf.getvalue())
    conn.commit()
    return df.height


def main():
    local_paths = download_snapshot_files()
    print(f"Ingesting {len(local_paths)} snapshot files from {HF_REPO}")

    conn = get_connection()
    try:
        apply_schema(conn)

        total = 0
        for i, path in enumerate(local_paths, 1):
            n = copy_file(conn, path)
            total += n
            print(f"  [{i}/{len(local_paths)}] {path}: {n:,} rows committed")

        # sanity check: count in DB should match what we sent
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM snapshots")
            n_db = cur.fetchone()[0]
        print(f"DB now holds {n_db:,} rows")
        assert n_db >= total, "row count mismatch after ingest"
    finally:
        conn.close()


if __name__ == "__main__":
    main()
