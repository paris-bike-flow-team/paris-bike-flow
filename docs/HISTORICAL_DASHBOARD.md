# Live and historical dashboard

Run from the repository root:

```bash
python -m streamlit run dashboard/app.py
```

The dashboard shares the team's `POSTGRES_TARGET=local|cloud` convention.
Use `POSTGRES_HOST/PORT/DB/USER/PASSWORD` locally, or the corresponding
`CLOUD_POSTGRES_*` variables for a Cloud SQL Auth Proxy endpoint. Environment
variables override `.env`. Optional `POSTGRES_SSLMODE` / `CLOUD_POSTGRES_SSLMODE`
support direct TLS endpoints. Keep credentials outside Git.

Both Compose configurations use `dashboard/app.py`. Local Docker connects to
the `postgres` service; cloud Docker connects to `cloud-sql-proxy`. Existing
proxy authentication must be configured by the deployment owner.

## Data and behavior

- Requires the current `database/schema.sql` (`public.snapshots`) and
  `database/stations_schema.sql` (`public.stations`). Apply these only to the
  intended database. Docker initialization runs only for an empty volume.
- Live map retains the existing freshness indicators and 60-second refresh.
- History provides station/date filters, hourly averages, min/max bikes,
  mechanical/electric bike averages, sample counts, and CSV download.
- Date ranges include both selected days in UTC and are limited to 31 days.
  Raw epoch predicates use the existing `(station_id, src_ts)` index.
- Missing values are excluded from each metric's average. The overall bike
  average is weighted by non-null bike samples, not by hours. Missing hours
  are not fabricated as zero. Lines are trends, not proof of uninterrupted collection.
- Historical and live observations now share `snapshots`. There is no source
  column; the old historical-priority aggregation on `station_observations`
  is not applicable. Duplicate station/timestamp rows are prevented by the
  shared unique index.
- Queries are read-only with 5-second connection and 15-second statement
  timeouts. History results are cached for 60 seconds; station metadata and
  bounds for 5 minutes. Refresh history clears these caches.
- Hourly results are calculated on demand, without creating persistent
  aggregate tables or modifying the shared Cloud SQL schema.

## Validation

```bash
python -m pytest tests/test_history.py -q
# Use an EMPTY disposable database. This suite refuses an existing snapshots table.
TEST_DATABASE_URL='postgresql://user:password@host:port/disposable_db' \
  python -m pytest tests/test_hourly_snapshots.py -q
```

The PostgreSQL fixture creates tables inside a rolled-back transaction and
tests UTC boundaries, station isolation, missing values, duplicates, and
repeatability. Never supply the production connection to this fixture.
Cloud SQL end-to-end validation requires an authenticated proxy and the
team's database credentials; local tests alone do not establish cloud access.
