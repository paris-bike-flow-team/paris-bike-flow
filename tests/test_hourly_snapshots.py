"""Real PostgreSQL tests. TEST_DATABASE_URL must refer to a disposable test DB."""
import os
from datetime import date
from pathlib import Path

import psycopg
import pytest

from dashboard.history_queries import HOURLY_QUERY, date_bounds


def test_dashboard_connection_is_read_only(monkeypatch):
    """Use the disposable connection to verify UTC and rejection of a write statement."""
    dsn = os.getenv("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set TEST_DATABASE_URL to a disposable database")
    from psycopg.conninfo import conninfo_to_dict
    from dashboard import db
    monkeypatch.setattr(db, "get_database_config", lambda: conninfo_to_dict(dsn))
    assert db.query_frame("SELECT current_setting('TimeZone') AS zone").iloc[0].zone == "UTC"
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        db.query_frame("CREATE TABLE public.should_not_exist (id int)")

@pytest.fixture
def conn():
    """Yield a connection with a fresh snapshots table and roll back the test data."""
    dsn = os.getenv("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set TEST_DATABASE_URL to an empty disposable database")
    with psycopg.connect(dsn) as connection:
        # Never initialize or alter existing application tables.
        assert connection.execute("SELECT to_regclass('public.snapshots')").fetchone()[0] is None
        connection.execute((Path(__file__).resolve().parents[1] / "database/schema.sql").read_text())
        yield connection
        connection.rollback()


def test_hourly_sql_boundaries_nulls_isolation_and_repeat(conn):
    """Exercise hourly grouping, station isolation and repeat reads on real PostgreSQL."""
    start, end = date_bounds(date(2026, 1, 1), date(2026, 1, 1))
    rows = [
        # Deliberately include values outside the range, another station, a
        # measured zero, null readings and a completely unobserved hour.
        (start - 1, 1, 99, 99, 99, 99),
        (start, 1, 10, 20, 7, 3),
        (start + 3599, 1, 20, 10, 15, 5),
        (start + 3600, 1, 0, 30, 0, 0),
        (start + 3601, 1, None, None, None, None),
        (start + 10800, 1, None, None, None, None),
        (end, 1, 99, 99, 99, 99),
        (start, 2, 99, 99, 99, 99),
    ]
    with conn.cursor() as cursor:
        cursor.executemany("INSERT INTO public.snapshots (src_ts, station_id, bikes, docks, mechanical, ebike) VALUES (%s,%s,%s,%s,%s,%s)", rows)
    params = {"station_id": 1, "start_ts": start, "end_ts": end}
    # A non-UTC session still yields the same absolute epoch-hour buckets.
    conn.execute("SET LOCAL TIME ZONE 'Asia/Kathmandu'")
    result = conn.execute(HOURLY_QUERY, params).fetchall()
    assert len(result) == 3
    assert int(result[0][0].timestamp()) == start
    assert result[0][1:5] == (15, 10, 20, 15)
    assert result[0][7:] == (2, 2, 2)
    assert result[1][1] == 0
    assert result[1][7:] == (2, 1, 1)
    assert result[2][1] is None
    assert result == conn.execute(HOURLY_QUERY, params).fetchall()
    assert conn.execute("SELECT count(*) FROM public.snapshots").fetchone()[0] == len(rows)
    with pytest.raises(psycopg.errors.UniqueViolation):
        with conn.transaction():
            conn.execute("INSERT INTO public.snapshots (src_ts, station_id) VALUES (%s, 1)", (start,))
