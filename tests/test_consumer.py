import json
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

from google.api_core.exceptions import ServiceUnavailable

from streaming.consumer import prepare_observations


def test_prepare_observations():
    """Test mapping a complete Vélib' station observation."""
    snapshot = {
        "observed_at": "2026-11-23T17:30:00Z",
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

    assert rows[0] == {
        "source": "live",
        "station_id": 213688169,
        "observed_at": datetime(
            2026, 11, 23, 17, 30, tzinfo=UTC
        ).isoformat(),
        "last_reported_at": datetime.fromtimestamp(
            1795451531, tz=UTC
        ).isoformat(),
        "bikes_available": 8,
        "docks_available": 27,
        "mechanical_available": 7,
        "ebikes_available": 1,
        "is_installed": True,
        "is_renting": True,
        "is_returning": False,
    }

def test_prepare_observations_missing_optional_fields():
    """Missing optional fields should remain None."""
    snapshot = {
        "observed_at": "2026-11-23T17:30:00Z",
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

    assert row["source"] == "live"
    assert row["station_id"] == 123
    assert row["bikes_available"] == 0
    assert row["docks_available"] == 10

    # Optional fields should remain None.
    assert row["last_reported_at"] is None
    assert row["mechanical_available"] is None
    assert row["ebikes_available"] is None
    assert row["is_installed"] is None
    assert row["is_renting"] is None
    assert row["is_returning"] is None



def test_handle_snapshot_success():
    """Acknowledge a message after successful BigQuery processing."""
    from streaming.consumer import handle_snapshot

    channel = MagicMock()
    method = MagicMock()
    method.delivery_tag = 42

    client = MagicMock()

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

    with patch("streaming.consumer.write_snapshot") as mock_write:
        mock_write.return_value = 1

        handle_snapshot(channel, method, None, body, client)

    mock_write.assert_called_once_with(
        client,
        snapshot["stations"],
        prepare_observations(snapshot),
    )

    channel.basic_ack.assert_called_once_with(delivery_tag=42)
    channel.basic_nack.assert_not_called()



def test_handle_snapshot_database_error():
    """Requeue the message and stop consuming if BigQuery fails."""
    from streaming.consumer import handle_snapshot

    channel = MagicMock()
    method = MagicMock()
    method.delivery_tag = 43

    client = MagicMock()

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

    with patch(
        "streaming.consumer.write_snapshot",
        side_effect=ServiceUnavailable("BigQuery unavailable"),
    ) as mock_write:
        handle_snapshot(channel, method, None, body, client)

    mock_write.assert_called_once()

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

    client = MagicMock()

    body = b"{invalid json}"

    with patch("streaming.consumer.write_snapshot") as mock_write:
        handle_snapshot(channel, method, None, body, client)

    channel.basic_nack.assert_called_once_with(
        delivery_tag=44,
        requeue=False,
    )

    channel.basic_ack.assert_not_called()
    channel.stop_consuming.assert_not_called()
    client.query.assert_not_called()
    mock_write.assert_not_called()

