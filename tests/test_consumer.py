import json
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import psycopg

from streaming.consumer import map_station, process_message, save_snapshot


def test_map_station():
    """Test mapping a complete Velib station record."""

    station = {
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

    observed_at = datetime(2026, 11, 23, 17, 30, tzinfo=UTC)

    result = map_station(station, observed_at)

    assert result["station_id"] == 213688169
    assert result["observed_at"] == observed_at
    assert result["source"] == "live"

    assert result["bikes_available"] == 8
    assert result["docks_available"] == 27
    assert result["mechanical_available"] == 7
    assert result["ebikes_available"] == 1

    assert result["is_installed"] is True
    assert result["is_renting"] is True
    assert result["is_returning"] is False

    assert result["last_reported_at"] == datetime.fromtimestamp(
        1795451531, tz=UTC
    )


def test_map_station_missing_optional_fields():
    """Missing optional fields should remain None."""

    station = {
        "station_id": 123,
        "num_bikes_available": 0,
        "num_docks_available": 10,
    }

    observed_at = datetime.now(UTC)

    result = map_station(station, observed_at)

    assert result["mechanical_available"] is None
    assert result["ebikes_available"] is None
    assert result["last_reported_at"] is None

    assert result["is_installed"] is None
    assert result["is_renting"] is None
    assert result["is_returning"] is None

    assert result["bikes_available"] == 0
    assert result["docks_available"] == 10





def test_save_snapshot():
    conn = MagicMock()

    snapshot = {
        "observed_at": "2026-11-23T17:30:00+00:00",
        "source": "live",
        "stations": [
            {
                "station_id": 123,
                "num_bikes_available": 5,
                "num_docks_available": 10,
                "num_bikes_available_types": [
                    {"mechanical": 3},
                    {"ebike": 2},
                ],
            }
        ],
    }



    save_snapshot(conn, snapshot)

    cursor = conn.cursor.return_value.__enter__.return_value

    assert cursor.execute.call_count == 1
    assert conn.commit.call_count == 1

    query, params = cursor.execute.call_args.args

    assert "INSERT INTO station_observations" in query
    assert params["station_id"] == 123
    assert params["bikes_available"] == 5
    assert params["mechanical_available"] == 3
    assert params["ebikes_available"] == 2



def test_process_message_success():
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

    channel = MagicMock()
    method = MagicMock()
    method.delivery_tag = 42

    body = json.dumps(snapshot).encode("utf-8")

    with (
        patch("streaming.consumer.psycopg.connect") as mock_connect,
        patch("streaming.consumer.save_snapshot") as mock_save,
    ):
        process_message(channel, method, body)

    mock_connect.assert_called_once()
    mock_save.assert_called_once()
    channel.basic_ack.assert_called_once_with(delivery_tag=42)
    channel.basic_nack.assert_not_called()



def test_process_message_database_error():
    snapshot = {
        "observed_at": "2026-11-23T17:30:00+00:00",
        "source": "live",
        "stations": [],
    }

    channel = MagicMock()
    method = MagicMock()
    method.delivery_tag = 43

    body = json.dumps(snapshot).encode("utf-8")

    with patch(
        "streaming.consumer.psycopg.connect",
        side_effect=psycopg.OperationalError("Database unavailable"),
    ):
        process_message(channel, method, body)

    channel.basic_ack.assert_not_called()
    channel.basic_nack.assert_called_once_with(
        delivery_tag=43,
        requeue=True,
    )
    channel.stop_consuming.assert_called_once()



def test_process_message_invalid_json():
    channel = MagicMock()
    method = MagicMock()
    method.delivery_tag = 44

    body = b"{invalid json}"

    process_message(channel, method, body)

    channel.basic_ack.assert_not_called()
    channel.basic_nack.assert_called_once_with(
        delivery_tag=44,
        requeue=True,
    )
    channel.stop_consuming.assert_called_once()    