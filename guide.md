# Velib → Cloud SQL PostgreSQL ingest — project guide

End-to-end pipeline: **service-account–authenticated Python script** reads Velib bike-availability snapshots and bulk-loads them into a Cloud SQL PostgreSQL database, with a second script to query the data back.
**Historical ingestion:** Hugging Face Parquet files →
Python (Polars + Cloud SQL Connector) →
Cloud SQL PostgreSQL.

**Live streaming:** Vélib API → Python producer →
RabbitMQ → Python consumer → Cloud SQL PostgreSQL →
Streamlit dashboard.

Both pipelines share the authoritative `database/schema.sql`
and use the same `public.snapshots` table.
---

## 0. Prerequisites

- A GCP (Google Cloud Platform) project with billing enabled
  (here: `concise-voice-512811-s1`)
- Google Cloud CLI (`gcloud`) installed
- Python 3.12 with a virtual environment (`.venv`)
- Python dependencies managed through `requirements.txt`
- Docker and Docker Compose for local integration testing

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

> **Important:** The shared Cloud SQL instance already exists.
> These commands are retained for infrastructure setup
> reference only. Do not recreate the instance or reset
> its password without coordinating with the team.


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


## 3. Project setup

The Paris Bike Flow project uses a shared `requirements.txt`
for Python dependency management.

Create a virtual environment if one does not already exist:

```bash
python3 -m venv .venv
```

Activate the virtual environment:

```bash
source .venv/bin/activate
```

Install project dependencies:

```bash
python -m pip install -r requirements.txt
```

Historical ingestion requires:

- cloud-sql-python-connector[psycopg]
- polars
- huggingface-hub

These dependencies are included in `requirements.txt`.

Never commit `.venv/`, `.env`, `key.json` or other credentials.



## 4. Files

Relevant project structure:

```text
paris-bike-flow/
├── database/
│   ├── schema.sql
│   └── stations_schema.sql
├── dashboard/
├── streaming/
├── ingest.py
├── requirements.txt
├── docker-compose.yml
├── key.json             # never committed
└── guide.md
```

### database/schema.sql

[View database schema](database/schema.sql)

This is the authoritative PostgreSQL schema shared by
historical ingestion and live streaming.

The snapshots table contains ten columns:

- src_ts
- station_id
- bikes
- docks
- mechanical
- ebike
- last_reported
- is_installed
- is_renting
- is_returning

The schema includes two indexes:

- idx_snapshots_station_ts: supports station and timestamp queries.
- uq_snapshots_station_ts: prevents duplicate observations
  for the same station and timestamp.

Type mapping: source int64/int16/int8 values map to
PostgreSQL BIGINT/SMALLINT/SMALLINT.

Timestamps are stored as Unix seconds (UTC) and can be
converted at query time using TO_TIMESTAMP(src_ts).

### ingest.py

[View historical ingestion script](ingest.py)

Responsible for loading historical Vélib' Parquet files
from Hugging Face into Cloud SQL PostgreSQL.

The ingestion process:

1. Discover and download historical Parquet files.
2. Validate the source schema.
3. Connect to Cloud SQL PostgreSQL.
4. Apply the shared database schema.
5. Process each daily file independently.
6. Bulk load records into a temporary staging table using COPY.
7. Insert new records into public.snapshots using
   ON CONFLICT (station_id, src_ts) DO NOTHING.
8. Commit the transaction and automatically drop the staging table.
9. Report the actual number of newly inserted rows.

Each file is processed in its own transaction.
Failed transactions are rolled back without leaving
partially inserted records.

Duplicate observations are skipped, allowing historical
ingestion to be safely repeated.


### requirements.txt

[View project dependencies](requirements.txt)

Contains the shared Python dependencies for historical
ingestion, live streaming, database connectivity,
dashboard visualization and testing.

### Authentication

The historical ingestion script currently uses the
Cloud SQL Python Connector with service account credentials.

Database passwords must be supplied through environment
variables.

Never commit key.json, .env or other credentials.

Standardizing authentication across all project services
is a future improvement.



## 5. Run

Activate the existing virtual environment:

```bash
source .venv/bin/activate
```

Ensure database credentials and Cloud SQL authentication
are configured before running ingestion.

```bash
python ingest.py
```

Example output:

```text
Ingesting 28 snapshot files from angelosaadeh/velib
[1/28] .../2026-10-27.parquet: 2,130,000 new rows inserted
...
Total new rows inserted: 58,948,993
```

Each daily file is processed in its own transaction:

1. Load the Parquet data into a temporary staging table using COPY.
2. Insert new observations into public.snapshots.
3. Skip duplicates using ON CONFLICT DO NOTHING.
4. Commit the transaction.
5. Automatically remove the temporary staging table.

The unique index on (station_id, src_ts) prevents duplicate
observations across historical and live ingestion.

Re-running ingestion is safe. Previously inserted observations
are skipped, and only new observations are inserted.

If all observations already exist, the number of newly
inserted rows will be zero.

**Do not truncate the shared snapshots table.**


### Performance

The initial historical backfill contains approximately
59 million rows and may take several hours.

Any changes to Cloud SQL instance sizing must be coordinated
with the team to avoid unnecessary costs and interruptions.

## 6. Moving to production (next steps)

1. **Secrets:** Use environment variables for database credentials.
   Never commit service account keys or passwords.

2. **Authentication:** Standardize cloud authentication across
   historical ingestion and live streaming services.

3. **Automated runs:** Schedule historical ingestion using
   a dedicated cloud job or another agreed scheduling mechanism.

4. **Schema management:** Use `database/schema.sql` as the
   single authoritative schema for historical and live observations.

5. **Duplicate prevention:** Maintain the unique index
   `uq_snapshots_station_ts` on `(station_id, src_ts)`.

6. **Incremental ingestion:** Implement daily file selection
   to avoid reprocessing the entire historical dataset.

7. **Monitoring:** Track inserted rows, ingestion failures,
   pipeline reliability and data freshness.

8. **Deployment:** Deploy the application to a shared Google
   Cloud VM (Virtual Machine) after successful integration testing.

## 7. Troubleshooting quick reference

| Symptom | Meaning | Fix |
|---|---|---|
| Invalid Tier (db-f1-micro) for ENTERPRISE_PLUS | Instance edition does not support the selected tier | Use `--edition=enterprise` when creating the instance |
| Permission denied in Google Cloud | Missing IAM (Identity and Access Management) permissions | Verify the active account and request the required permissions |
| Address already in use | Another service occupies the selected port | Check running services and use an available port |
| Password authentication failed | Incorrect database credentials | Verify the database user and `DB_PASSWORD` |
| KeyError: DB_PASSWORD | Required environment variable is missing | Set `DB_PASSWORD` before running ingestion |
| ModuleNotFoundError | Required dependency is missing | Activate `.venv` and install `requirements.txt` |
| Schema mismatch | Unexpected source columns | Inspect the Parquet schema and validate against `COLUMNS` |
| Schema file not found | Incorrect schema path | Verify `database/schema.sql` exists |
| Unique constraint violation | Existing duplicate data or incorrect insertion logic | Inspect duplicate records and verify the staging-table implementation |
| Zero new rows inserted | All observations in the processed file may already exist | Expected when reprocessing previously loaded data |
| Ingestion interrupted | Current file transaction may have failed | Verify the transaction outcome and restart ingestion |
| Historical ingestion is slow | Large dataset or limited database resources | Monitor per-file progress and coordinate resource changes with the team |
| Query consumes too much memory | Too many rows retrieved at once | Use WHERE filters and LIMIT |
| Dashboard data is stale | Streaming pipeline may be interrupted | Check producer, RabbitMQ, consumer and database connectivity |

### Important safety rules

- Never truncate the shared snapshots table.
- Never commit database credentials or service account keys.
- Test schema and ingestion changes locally before cloud deployment.
- Coordinate cloud infrastructure changes with the team.
- Preserve both historical and live observations.

