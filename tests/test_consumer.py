import json
from datetime import datetime, timezone
from unittest.mock import MagicMock

import psycopg
import pytest

from streaming.consumer import (
    get_postgres_config,
    handle_snapshot,
    prepare_observations,
)

UTC = timezone.utc  # noqa: UP017


def test_prepare_observations():
    """Test mapping a complete Vélib station to the cloud schema."""
    snapshot = {
        "observed_at": "2026-11-23T17:30:00+00:00",
        "source": "live",
        "stations": [
            {
                "station_id": 213688169,
                "num_bikes_available": 8,
                "num_docks_available": 27,
                "num_bikes_available_types": [
                    {"mechanical": 7},
                    {"ebike": 1},
                ],
                "is_installed": 1,
                "is_renting": 1,
                "is_returning": 0,
                "last_reported": 1795451531,
            }
        ],
    }

    rows = prepare_observations(snapshot)

    expected_ts = int(
        datetime(2026, 11, 23, 17, 30, tzinfo=UTC).timestamp()
    )

    assert len(rows) == 1
    assert rows[0] == (
        expected_ts,
        213688169,
        8,
        27,
        7,
        1,
        1795451531,
        1,
        1,
        0,
    )



def test_prepare_observations_missing_optional_fields():
    """Missing optional fields should remain None."""
    snapshot = {
        "observed_at": "2026-11-23T17:30:00+00:00",
        "source": "live",
        "stations": [
            {
                "station_id": 123,
                "num_bikes_available": 0,
                "num_docks_available": 10,
            }
        ],
    }

    rows = prepare_observations(snapshot)

    expected_ts = int(
        datetime(2026, 11, 23, 17, 30, tzinfo=UTC).timestamp()
    )

    assert len(rows) == 1
    assert rows[0] == (
        expected_ts,
        123,
        0,
        10,
        None,
        None,
        None,
        None,
        None,
        None,
    )


@pytest.mark.parametrize(
    "timestamp",
    [
        "2026-11-23T17:30:00Z",
        "2026-11-23T17:30:00+00:00",
        "2026-11-23T18:30:00+01:00",
    ],
)
def test_prepare_observations_timestamp_formats(timestamp):
    """Equivalent timestamps should produce the same Unix timestamp."""
    snapshot = {
        "observed_at": timestamp,
        "source": "live",
        "stations": [
            {
                "station_id": 123,
                "num_bikes_available": 5,
                "num_docks_available": 10,
            }
        ],
    }

    rows = prepare_observations(snapshot)

    expected_ts = int(
        datetime(2026, 11, 23, 17, 30, tzinfo=UTC).timestamp()
    )

    assert rows[0][0] == expected_ts




def test_handle_snapshot_success():
    """Acknowledge a message after successful database processing."""
    channel = MagicMock()
    method = MagicMock()
    method.delivery_tag = 42

    db = MagicMock()
    cursor = db.cursor.return_value.__enter__.return_value
    cursor.rowcount = 1

    snapshot = {
        "observed_at": "2026-11-23T17:30:00+00:00",
        "source": "live",
        "stations": [
            {
                "station_id": 123,
                "num_bikes_available": 5,
                "num_docks_available": 10,
            }
        ],
    }

    body = json.dumps(snapshot).encode("utf-8")

    handle_snapshot(channel, method, None, body, db)

    cursor.executemany.assert_called_once()
    query, rows = cursor.executemany.call_args.args

    assert "INSERT INTO public.snapshots" in query
    assert "ON CONFLICT (station_id, src_ts) DO NOTHING" in query
    assert len(rows) == 1
    assert len(rows[0]) == 10

    db.transaction.assert_called_once()
    channel.basic_ack.assert_called_once_with(delivery_tag=42)
    channel.basic_nack.assert_not_called()


def test_handle_snapshot_ack_after_commit():
    """Acknowledge only after the database transaction commits."""
    channel = MagicMock()
    method = MagicMock()
    method.delivery_tag = 45

    db = MagicMock()
    cursor = db.cursor.return_value.__enter__.return_value
    cursor.rowcount = 1

    transaction = db.transaction.return_value

    events = []

    transaction.__exit__.side_effect = (
        lambda *args: events.append("commit")
    )

    channel.basic_ack.side_effect = (
        lambda **kwargs: events.append("ack")
    )

    snapshot = {
        "observed_at": "2026-11-23T17:30:00+00:00",
        "source": "live",
        "stations": [
            {
                "station_id": 123,
                "num_bikes_available": 5,
                "num_docks_available": 10,
            }
        ],
    }

    body = json.dumps(snapshot).encode("utf-8")

    handle_snapshot(channel, method, None, body, db)

    assert events == ["commit", "ack"]
    channel.basic_ack.assert_called_once_with(delivery_tag=45)



def test_handle_snapshot_duplicate(capsys):
    """Duplicate observations should be acknowledged without reinsertion."""
    channel = MagicMock()
    method = MagicMock()
    method.delivery_tag = 46

    db = MagicMock()
    cursor = db.cursor.return_value.__enter__.return_value

    # PostgreSQL skips the existing observation.
    cursor.rowcount = 0

    snapshot = {
        "observed_at": "2026-11-23T17:30:00+00:00",
        "source": "live",
        "stations": [
            {
                "station_id": 123,
                "num_bikes_available": 5,
                "num_docks_available": 10,
            }
        ],
    }

    body = json.dumps(snapshot).encode("utf-8")

    handle_snapshot(channel, method, None, body, db)

    cursor.executemany.assert_called_once()
    channel.basic_ack.assert_called_once_with(delivery_tag=46)
    channel.basic_nack.assert_not_called()

    output = capsys.readouterr().out

    assert "Inserted 0/1 observations" in output
    assert "duplicates=1" in output



def test_handle_snapshot_database_error():
    """Requeue the message and stop consuming if PostgreSQL fails."""
    from streaming.consumer import handle_snapshot

    channel = MagicMock()
    method = MagicMock()
    method.delivery_tag = 43

    db = MagicMock()
    db.transaction.return_value.__enter__.side_effect = (
        psycopg.OperationalError("Database unavailable")
    )

    snapshot = {
        "observed_at": "2026-11-23T17:30:00+00:00",
        "source": "live",
        "stations": [
            {
                "station_id": 123,
                "num_bikes_available": 5,
                "num_docks_available": 10,
            }
        ],
    }

    body = json.dumps(snapshot).encode("utf-8")

    handle_snapshot(channel, method, None, body, db)

    channel.basic_nack.assert_called_once_with(
        delivery_tag=43,
        requeue=True,
    )
    channel.stop_consuming.assert_called_once()
    channel.basic_ack.assert_not_called()




def test_handle_snapshot_invalid_json():
    """Reject invalid JSON without retrying it."""
    from streaming.consumer import handle_snapshot

    channel = MagicMock()
    method = MagicMock()
    method.delivery_tag = 44
    db = MagicMock()

    body = b"{invalid json}"

    handle_snapshot(channel, method, None, body, db)

    channel.basic_nack.assert_called_once_with(
        delivery_tag=44,
        requeue=False,
    )
    channel.basic_ack.assert_not_called()
    db.transaction.assert_not_called()




@pytest.mark.parametrize("target", ["local", "cloud"])
def test_get_postgres_config(monkeypatch, target):
    """Select the correct PostgreSQL connection configuration."""
    monkeypatch.setenv("POSTGRES_TARGET", target)

    monkeypatch.setenv("POSTGRES_HOST", "localhost")
    monkeypatch.setenv("POSTGRES_PORT", "5432")
    monkeypatch.setenv("POSTGRES_DB", "paris_bike_flow")
    monkeypatch.setenv("POSTGRES_USER", "local_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "local_test_password")

    monkeypatch.setenv("CLOUD_POSTGRES_HOST", "127.0.0.1")
    monkeypatch.setenv("CLOUD_POSTGRES_PORT", "5433")
    monkeypatch.setenv("CLOUD_POSTGRES_DB", "velib")
    monkeypatch.setenv("CLOUD_POSTGRES_USER", "cloud_user")
    monkeypatch.setenv(
        "CLOUD_POSTGRES_PASSWORD", "cloud_test_password"
    )

    config = get_postgres_config()

    if target == "cloud":
        assert config == {
            "host": "127.0.0.1",
            "port": 5433,
            "dbname": "velib",
            "user": "cloud_user",
            "password": "cloud_test_password",
        }
    else:
        assert config == {
            "host": "localhost",
            "port": 5432,
            "dbname": "paris_bike_flow",
            "user": "local_user",
            "password": "local_test_password",
        }



def test_get_postgres_config_invalid_target(monkeypatch):
    """Reject an unsupported database target."""
    monkeypatch.setenv("POSTGRES_TARGET", "invalid")

    with pytest.raises(ValueError, match="Invalid POSTGRES_TARGET"):
        get_postgres_config()
