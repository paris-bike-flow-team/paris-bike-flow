# Live and historical dashboard

Paris Bike Flow opens on **Live map**, where riders can search stations, filter by availability and inspect the latest station reports. Select **History** at the top to explore how many bikes and free docks were available at one station over time. Both pages share the [Streamlit entry point](../dashboard/app.py) and [database connection helper](../dashboard/db.py).

## Explore one station

1. Open **History** and select a station by name and ID. The picker lists stations from `public.stations`; the dates underneath come from that station's earliest and latest `src_ts` in `public.snapshots`.
2. Choose **Latest day**, **Last 7 days** (default), **Last 30 days** or **Custom**. Presets end on the station's latest observation date and stop at its first available date. Custom accepts two ordered dates inside those bounds, up to 31 calendar days inclusive.
3. Read the cards alongside the observation count and hours with readings. Then compare the hourly charts or open **Hourly data and CSV export** for the underlying figures. **Refresh history** clears all three History data caches.

![Station and period controls, average, minimum and maximum bikes, and hours with readings](images/historical-dashboard.png)

## How a selection becomes a chart

```mermaid
flowchart TD
    U["Station and dates"] --> S["Streamlit History page"]
    S --> C["Cached hourly query"]
    C -->|Cache miss| P[("PostgreSQL: public.snapshots")]
    P --> D["DataFrame: observed hours"]
    C -->|Cache hit| D
    D --> G["Complete UTC hourly grid"]
    G --> V["Availability charts"]
    D --> K["Period metrics, table and CSV"]
```

[History queries](../dashboard/history_queries.py) convert the start date to midnight UTC and the end date to midnight UTC **the following day**. For 25 November alone, SQL includes readings from 00:00 on the 25th up to, but excluding, 00:00 on the 26th. The [hourly query](../database/hourly_snapshots.sql) filters on station ID and raw Unix seconds, then groups by `floor(src_ts / 3600.0)`. PostgreSQL computes the aggregates on demand and returns observed hours in chronological order. The source is the indexed snapshots table. See [ADR-006 on hourly aggregation](adr/006-hourly-aggregations.md), [ADR-007 on indexed PostgreSQL storage](adr/007-indexed-postgresql-table.md) and [ADR-010 on Streamlit visualization](adr/010-streamlit-visualization.md).

## Reading the metrics and charts

| Display | What it measures |
| --- | --- |
| Average bikes | Mean across all valid bike readings in the selection. Each hourly mean is weighted by its `bike_sample_count`. An hour with more readings contributes more. |
| Minimum / Maximum bikes | Smallest and largest individual bike counts observed during the period. The line can stay above the minimum or below the maximum because it plots hourly means. |
| Hourly bike availability | Line showing the mean number of available bikes within each UTC hour. |
| Mechanical vs electric bikes | Bars comparing mean available bikes of each type by **hour of day**. Across multiple dates, the chart gives each available hourly mean for that clock hour equal weight. |
| Available docks over time | Area chart showing the mean number of free docking spaces per UTC hour. |
| Coverage | Total source observations and the number of hours containing any snapshot, out of all hours in the selection. A snapshot can have a missing bike or dock count. |

SQL excludes nulls separately for each metric. A measured zero means the station reported zero bikes or free docks. An unobserved hour has no SQL row. The chart grid leaves its values missing. If all bike readings in the selection are null, the three bike cards show a dash. Availability describes station inventory. Estimating rentals or demand would require trip records or other evidence of arrivals and departures.

![Hourly bike availability line, bike-type comparison by UTC hour and free-dock area chart](images/historical-hourly-availability.png)

## CSV export

Expand **Hourly data and CSV export** and select **Download hourly CSV**. The UTF-8 file is named `station-{station_id}-{start}-{end}.csv`. It contains the same rows as the table for the selected station and dates, in ascending time order, without a DataFrame index. Use it to check the charts in a spreadsheet or to combine hourly results while preserving sample counts.

| CSV column | Meaning and unit |
| --- | --- |
| `hour_start` | Start of the UTC hour, e.g. `2026-11-25 08:00:00+00:00`. |
| `avg_bikes`, `min_bikes`, `max_bikes` | Mean, smallest and largest available-bike counts within that hour. |
| `avg_docks` | Mean free docking spaces per valid dock reading. |
| `avg_mechanical`, `avg_ebike` | Mean available mechanical and electric bikes, each over its own valid readings. |
| `observation_count` | Number of snapshot rows in the hour, including rows with null counts. |
| `bike_sample_count`, `dock_sample_count` | Number of non-null total-bike and dock readings respectively. |

Missing metric values are blank fields. An hour with observations but entirely null bike counts still gets a row. A completely unobserved hour is omitted from the export.

## Run and connect

From the repository root, with the project environment active, run:

```bash
python -m streamlit run dashboard/app.py
```

Configure `POSTGRES_TARGET` in the process environment or a local `.env` file. Existing process variables take precedence. See the [environment example](../.env.example) and [deployment guide](DEPLOYMENT.md) for setup.

| Target | Connection values | Endpoint |
| --- | --- | --- |
| `local` (default) | `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Local PostgreSQL. Local Compose uses its `postgres` service name. |
| `cloud` | The corresponding `CLOUD_POSTGRES_*` variables | An authenticated Cloud SQL Auth Proxy. A host process connects to the proxy listener; cloud Compose connects to its `cloud-sql-proxy` service. |

An optional `POSTGRES_SSLMODE` or `CLOUD_POSTGRES_SSLMODE` is passed to Psycopg. Each database call opens a short-lived PostgreSQL connection, starts a read-only transaction, sets a 15-second statement timeout and selects UTC. The connection attempt has a separate 5-second timeout. The helper fetches the rows and column names into a pandas DataFrame. Context managers close the cursor and connection and handle commit or rollback. The dashboard reads [snapshots](../database/schema.sql) and [station metadata](../database/stations_schema.sql).

## Caching and performance

| Streamlit cache | Key | TTL | Maximum entries |
| --- | --- | ---: | ---: |
| Station list | No selection arguments | 300 s | 16 |
| First and last timestamps | Station ID | 300 s | 256 |
| Hourly results | Station ID, start date, end date | 60 s | 256 |

A station lookup uses two ordered, one-row timestamp queries. Hourly SQL restricts both station and time before grouping. A 31-day selection can return at most 744 hourly rows. Cache lifetimes, connection and statement timeouts are configuration limits. To measure latency for a deployment, time a specific station and date range and record whether the application cache was warm.

## Empty results, errors and limitations

- An empty station list prompts the user to load metadata. A station without snapshots prompts a different selection. A valid date range with no observations prompts a different range.
- An incomplete custom range requests both dates. Reversed dates and ranges longer than 31 days fail validation before the hourly query. A database or processing exception shows a generic message that offers **Refresh history** after checking connectivity.
- Live and historical observations share one table without source labels. The unique station/timestamp index prevents duplicate keys. The data cannot establish which source supplied a given row.
- Sampling frequency can vary. Hourly averages can hide brief shortages, and a line between readings cannot establish continuous coverage. Possible improvements include per-hour coverage warnings and a choice of display timezone for Paris riders.

## Validation

Run the [History regression tests](../tests/test_history.py) from the repository root:

```bash
python -m pytest tests/test_history.py -v
```

These use fixtures and Streamlit AppTest to exercise date bounds, missing hours, cloud configuration, empty and error states, the weighted cards, date and station changes, CSV control visibility and navigation.

The [PostgreSQL integration tests](../tests/test_hourly_snapshots.py) need an **empty, disposable database**. On a development system with `pg_virtualenv` and the PostgreSQL server tools installed, run:

```bash
pg_virtualenv env TEST_DATABASE_URL=postgresql:///postgres python -m pytest tests/test_hourly_snapshots.py -v
```

Alternatively, set `TEST_DATABASE_URL` to an isolated test database before running that test file. Without the variable both tests skip. They check read-only transactions and UTC, boundary timestamps, unrelated stations, nulls and zeros, duplicate keys and repeatable SQL results. The schema fixture rolls back its changes.
