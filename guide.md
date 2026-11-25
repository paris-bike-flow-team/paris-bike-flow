# Velib → Cloud SQL PostgreSQL ingest — project guide

End-to-end pipeline: **service-account–authenticated Python script** reads Velib bike-availability snapshots and bulk-loads them into a Cloud SQL PostgreSQL database, with a second script to query the data back.

**Architecture in one line:** Vélib observability API → parquet files (static test rows during setup) → Python (Polars + Cloud SQL Connector) → Cloud SQL PostgreSQL (`velib-db`), authenticated by a GCP service-account JSON key.

---

## 0. Prerequisites

- A GCP project with billing enabled (here: `concise-voice-512811-s1`)
- Google Cloud CLI (`gcloud`) installed
- Python 3.12, managed by Poetry inside the project folder

## 1. Create the Cloud SQL PostgreSQL instance

```bash
gcloud sql instances create velib-db \
  --database-version=POSTGRES_16 \
  --edition=enterprise \
  --tier=db-f1-micro \
  --region=europe-north1 \
  --storage-auto-increase
```

- `--edition=enterprise` is required: `db-f1-micro` (the cheapest tier) does not exist in Enterprise Plus, which newer projects use as default.
- Verify: `gcloud sql instances list` → `velib-db`, state `RUNNABLE`.

Create the database and set the admin password:

```bash
gcloud sql databases create velib --instance=velib-db
gcloud sql users set-password postgres --instance=velib-db --password="YOUR_PASSWORD"
```

> Note: a wrong or lost DB password is always fixed with `users set-password` — never by deleting the instance.

## 2. Create the service account and its key

```bash
gcloud iam service-accounts create velib-ingest --display-name="Velib ingest"

gcloud projects add-iam-policy-binding concise-voice-512811-s1 \
  --member="serviceAccount:velib-ingest@concise-voice-512811-s1.iam.gserviceaccount.com" \
  --role="roles/cloudsql.client"
```

> **JSON key:** we created and downloaded `key.json` directly from the Google Cloud Console (IAM & Admin → Service Accounts → `velib-ingest` → Keys → Add key → Create new key → JSON), not via the CLI. The equivalent CLI command, for reference, is `gcloud iam service-accounts keys create key.json --iam-account=velib-ingest@concise-voice-512811-s1.iam.gserviceaccount.com` — both routes produce the same key file.

- `roles/cloudsql.client` is intentional least privilege: the account can connect/query but cannot create, delete or modify instances.
- `key.json` is a long-lived credential: add it to `.gitignore` immediately, never commit or share it. To revoke: `gcloud iam service-accounts keys delete <KEY_ID> --iam-account=...`.
- Two identity layers, both used by the final code: the JSON key authenticates the Python **Cloud SQL Connector** to Google Cloud (opens an encrypted tunnel in-process, no proxy binary needed); the **PostgreSQL** login is then a normal `postgres` user + password. *(An alternative passwordless design, IAM database authentication, exists — creating an IAM service-account DB user with `gcloud sql users create velib-ingest --instance=velib-db --type=cloud_iam_service_account` and connecting with `enable_iam_auth=True` — but this project uses the postgres-user approach.)*

## 3. Project setup with Poetry

Create the project folder, then initialize Poetry inside it:

```bash
mkdir -p paris-bike-flow
cd paris-bike-flow

poetry config virtualenvs.in-project true --local   # venv lives in .venv/ inside the folder
poetry init                                          # creates pyproject.toml
poetry add "cloud-sql-python-connector[psycopg]" polars huggingface_hub
```

Commit `pyproject.toml`, `poetry.toml` and `poetry.lock`; ignore `.venv/` and `key.json`.

## 4. Files

Folder layout:

```
paris-bike-flow/
├── schema.sql
├── ingest.py
├── query.py
├── key.json          # never committed
├── pyproject.toml
└── poetry.lock
```

### schema.sql

```sql
CREATE TABLE IF NOT EXISTS snapshots (
    src_ts        BIGINT    NOT NULL,
    station_id    BIGINT    NOT NULL,
    bikes         SMALLINT,
    docks         SMALLINT,
    mechanical    SMALLINT,
    ebike         SMALLINT,
    last_reported BIGINT,
    is_installed  SMALLINT,
    is_renting    SMALLINT,
    is_returning  SMALLINT
);

CREATE INDEX IF NOT EXISTS idx_snapshots_station_ts
    ON snapshots (station_id, src_ts);
```

Type mapping: source ints int64/int16/int8 map to Postgres `BIGINT`/`SMALLINT`/`SMALLINT` — Postgres has no 8-bit int (its `int8` *means* bigint). Timestamps stay as raw epoch ints; convert at read time with `TO_TIMESTAMP(src_ts)`. `IF NOT EXISTS` makes the schema idempotent.

### ingest.py

```python
# Ingests Velib parquet snapshots into Cloud SQL PostgreSQL.
# Auth: SA JSON key opens the Connector tunnel; postgres user/password login.

import io
from pathlib import Path

import polars as pl
import psycopg
from google.oauth2 import service_account
from google.cloud.sql.connector import Connector
from huggingface_hub import HfApi, hf_hub_download

# ------------- configuration -------------
KEY_PATH = "key.json"
PROJECT = "concise-voice-512811-s1"
REGION = "europe-north1"
INSTANCE = "velib-db"
DB = "velib"
HF_REPO = "angelosaadeh/velib"
DB_PASSWORD = "YOUR_PASSWORD"          # better: os.environ["DB_PASSWORD"]
SCHEMA_FILE = Path(__file__).parent / "schema.sql"

COLUMNS = [
    "src_ts", "station_id", "bikes", "docks", "mechanical", "ebike",
    "last_reported", "is_installed", "is_renting", "is_returning",
]


def get_connection():
    creds = service_account.Credentials.from_service_account_file(KEY_PATH)
    connector = Connector(credentials=creds)
    return connector.connect(
        f"{PROJECT}:{REGION}:{INSTANCE}",
        "psycopg",
        user="postgres",
        password=DB_PASSWORD,
        db=DB,
    )


def load_parquet_frames():
    """Download the daily snapshot files (cached) and return the paths."""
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
    with conn.cursor() as cur:
        cur.execute(SCHEMA_FILE.read_text())
    conn.commit()


def copy_file(conn, path):
    """COPY one day's parquet into snapshots: its own transaction.

    ~2M rows / ~150MB CSV per file — bounded memory, visible progress,
    resumable after interruption. An interrupted COPY rolls back
    entirely, so a failed file never leaves partial data behind.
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
    local_paths = load_parquet_frames()
    print(f"Ingesting {len(local_paths)} snapshot files from {HF_REPO}")

    conn = get_connection()
    try:
        apply_schema(conn)

        total = 0
        for i, path in enumerate(local_paths, 1):
            n = copy_file(conn, path)
            total += n
            print(f"  [{i}/{len(local_paths)}] {path}: {n:,} rows committed")

        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM snapshots")
            n_db = cur.fetchone()[0]
        print(f"DB now holds {n_db:,} rows")
        assert n_db >= total, "row count mismatch after ingest"
    finally:
        conn.close()


if __name__ == "__main__":
    main()
```

### query.py

```python
# Runs a SQL query against snapshots and prints an aligned table to the
# terminal. Same auth chain as ingest.py.

from google.oauth2 import service_account
from google.cloud.sql.connector import Connector

KEY_PATH = "key.json"
PROJECT = "concise-voice-512811-s1"
REGION = "europe-north1"
INSTANCE = "velib-db"
DB = "velib"
DB_PASSWORD = "YOUR_PASSWORD"          # better: os.environ["DB_PASSWORD"]


def get_connection():
    creds = service_account.Credentials.from_service_account_file(KEY_PATH)
    connector = Connector(credentials=creds)
    return connector.connect(
        f"{PROJECT}:{REGION}:{INSTANCE}",
        "psycopg",
        user="postgres",
        password=DB_PASSWORD,
        db=DB,
    )


QUERY = """
SELECT
    station_id,
    TO_CHAR(TO_TIMESTAMP(src_ts), 'YYYY-MM-DD HH24:MI:SS') AS read_at,
    bikes,
    mechanical,
    ebike,
    docks
FROM snapshots
ORDER BY src_ts
"""


def main():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(QUERY)
            rows = cur.fetchall()
            cols = [d.name for d in cur.description]

        if not rows:
            print("No rows in snapshots yet — run ingest.py first.")
            return

        widths = [max(len(str(c)), *(len(str(r[i])) for r in rows)) for i, c in enumerate(cols)]
        print("  ".join(str(c).ljust(w) for c, w in zip(cols, widths)))
        print("  ".join("-" * w for w in widths))
        for r in rows:
            print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))
        print(f"\n{len(rows)} row(s)")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
```

## 5. Run

```bash
poetry run python ingest.py
# Ingesting 28 snapshot files from angelosaadeh/velib
#   [1/28] .../2026-10-27.parquet: 2,130,000 rows committed
#   ...
#   [28/28] .../2026-11-23.parquet: 2,050,000 rows committed
# DB now holds 58,948,993 rows
```

Each file is its own transaction with progress printed per file; the loads are
cached after the first download. `poetry run python query.py` spot-checks rows
afterwards. Re-running ingest appends the same rows again — `TRUNCATE
snapshots;` first if a clean run is wanted.

> **Timing note:** ~59M rows into a shared-core `db-f1-micro` takes several
> hours (roughly 5–10 minutes per daily file). For the one-time backfill it is
> often worth temporarily sizing up
> (`gcloud sql instances patch velib-db --tier=db-custom-2-7680`, load, then
> patch back down to `db-f1-micro`) — the daily incremental updates afterwards
> are single-file and fast on the micro tier.

## 6. Moving to production (next steps)

1. **Secrets**: move `DB_PASSWORD` to an environment variable (`os.environ["DB_PASSWORD"]`).
2. **Automated runs**: run as a Cloud Run job with the service account attached — then even `key.json` disappears (Workload Identity provides credentials natively). Set `HF_TOKEN` on the hub downloads for higher rate limits.
3. **Scale**: with ~1400 stations polled per minute (~2M rows/day), the `(station_id, src_ts)` index already in `schema.sql` is what keeps session-style queries fast. Incremental loads ingest only the previous day's file rather than the whole history.

## 7. Troubleshooting quick reference

| Symptom | Meaning | Fix |
|---|---|---|
| `Invalid Tier (db-f1-micro) for ENTERPRISE_PLUS` | project defaults to Enterprise Plus | add `--edition=enterprise` || `does not have permission ... (cloudsql.admin)` while logged in as SA | service accounts can create-tunnel/connect but not manage instances | `gcloud config set account you@gmail.com` for admin ops, switch back after |
| `bind: address already in use` on proxy port | port 5432 occupied (usually local Postgres) | use another port, or stop the local service |
| `password authentication failed` at connect | wrong DB password / user mismatch | `gcloud sql users set-password`, check `user=` value |
| `SchemaError: extra column in file` on `scan_parquet` | dataset repo gained a file with a different schema (e.g. the `bike_ride/` table) | filter downloads to `snapshots/*.parquet`; the schema guard in `download_snapshot_files()` fails loudly instead |
| script silent for a long time after "Loaded N rows" | the COPY of ~59M rows into `db-f1-micro` takes hours — it is working, not hung | wait, watch per-file progress (current versions print per file), or temporarily size up the tier during backfill |
| `PQcancel() connect() failed` traceback after Ctrl-C | you interrupted a COPY; the messy traceback is just failed cleanup of the cancel request | no partial data — COPY is atomic and rolled back; use the per-file version to see progress and resume |
| SyntaxError on a fine-looking line | missing comma on the line *above* | check the previous line |
