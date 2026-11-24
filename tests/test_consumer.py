import json

from datetime import datetime, timezone
UTC = timezone.utc
from unittest.mock import MagicMock, patch

import psycopg
import pytest

from streaming.consumer import prepare_observations


def test_prepare_observations():
    """Test mapping a complete Vélib' station observation."""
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

    assert len(rows) == 1
    assert rows[0] == (
        "live",
        213688169,
        #datetime(2026, 11, 23, 17, 30, tzinfo=UTC),
        #datetime.fromtimestamp(1795451531, tz=UTC),
        datetime(2026, 11, 23, 17, 30, tzinfo=timezone.utc),
        datetime.fromtimestamp(1795451531, tz=timezone.utc),
        8,
        27,
        7,
        1,
        True,
        True,
        False,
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

    assert len(rows) == 1

    row = rows[0]

    assert row[0] == "live"
    assert row[1] == 123
    assert row[4] == 0
    assert row[5] == 10

    # Optional fields should remain None
    assert row[3] is None
    assert row[6:] == (None, None, None, None, None)




def test_insert_missing_stations_existing():
    """Existing stations should not trigger an API request or insertion."""
    from streaming.consumer import insert_missing_stations

    cursor = MagicMock()
    cursor.fetchall.return_value = [(123,)]

    stations = [{"station_id": 123}]

    with patch("streaming.consumer.requests.get") as mock_get:
        insert_missing_stations(cursor, stations)

    cursor.execute.assert_called_once()
    cursor.executemany.assert_not_called()
    mock_get.assert_not_called()



def test_insert_missing_stations_new():
    """Missing stations should be registered using API metadata."""
    from streaming.consumer import insert_missing_stations

    cursor = MagicMock()
    cursor.fetchall.return_value = []  # No stations exist yet

    metadata = {
        "data": {
            "stations": [
                {
                    "station_id": 123,
                    "stationCode": "123",
                    "name": "Test Paris Station",
                    "lat": 48.8566,
                    "lon": 2.3522,
                    "capacity": 20,
                }
            ]
        }
    }

    with patch("streaming.consumer.requests.get") as mock_get:
        mock_get.return_value.json.return_value = metadata

        insert_missing_stations(cursor, [{"station_id": 123}])

    mock_get.assert_called_once()
    cursor.executemany.assert_called_once()

    query, rows = cursor.executemany.call_args.args

    assert "INSERT INTO stations" in query
    assert rows == [(123, "123", "Test Paris Station", 48.8566, 2.3522, 20)]



def test_handle_snapshot_success():
    """Acknowledge a message after successful database processing."""
    from streaming.consumer import handle_snapshot

    channel = MagicMock()
    method = MagicMock()
    method.delivery_tag = 42

    db = MagicMock()
    cursor = db.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = [(123,)]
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

    assert "INSERT INTO station_observations" in query
    assert len(rows) == 1
    assert len(rows[0]) == 11

    db.transaction.assert_called_once()
    channel.basic_ack.assert_called_once_with(delivery_tag=42)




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


# def test_process_message_success():
#     snapshot = {
#         "observed_at": "2026-11-23T17:30:00+00:00",
#         "source": "live",
#         "stations": [
#             {
#                 "station_id": 123,
#                 "num_bikes_available": 5,
#                 "num_docks_available": 10,
#             }
#         ],
#     }

#     channel = MagicMock()
#     method = MagicMock()
#     method.delivery_tag = 42

#     body = json.dumps(snapshot).encode("utf-8")

#     with (
#         patch("streaming.consumer.psycopg.connect") as mock_connect,
#         patch("streaming.consumer.save_snapshot") as mock_save,
#     ):
#         process_message(channel, method, body)

#     mock_connect.assert_called_once()
#     mock_save.assert_called_once()
#     channel.basic_ack.assert_called_once_with(delivery_tag=42)
#     channel.basic_nack.assert_not_called()



# def test_process_message_database_error():
#     snapshot = {
#         "observed_at": "2026-11-23T17:30:00+00:00",
#         "source": "live",
#         "stations": [],
#     }

#     channel = MagicMock()
#     method = MagicMock()
#     method.delivery_tag = 43

#     body = json.dumps(snapshot).encode("utf-8")

#     with patch(
#         "streaming.consumer.psycopg.connect",
#         side_effect=psycopg.OperationalError("Database unavailable"),
#     ):
#         process_message(channel, method, body)

#     channel.basic_ack.assert_not_called()
#     channel.basic_nack.assert_called_once_with(
#         delivery_tag=43,
#         requeue=True,
#     )
#     channel.stop_consuming.assert_called_once()



# def test_process_message_invalid_json():
#     channel = MagicMock()
#     method = MagicMock()
#     method.delivery_tag = 44

#     body = b"{invalid json}"

#     process_message(channel, method, body)

#     channel.basic_ack.assert_not_called()
#     channel.basic_nack.assert_called_once_with(
#         delivery_tag=44,
#         requeue=True,
#     )
#     channel.stop_consuming.assert_called_once()    