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



def test_insert_missing_stations_existing(monkeypatch):
    """Existing stations should not trigger an API request or insertion."""
    from streaming.consumer import insert_missing_stations

    monkeypatch.setenv("GCP_PROJECT_ID", "test-project")
    monkeypatch.setenv("BIGQUERY_DATASET", "test_dataset")

    client = MagicMock()

    client.query.return_value.result.return_value = [
        MagicMock(station_id=123)
    ]

    stations = [{"station_id": 123}]

    with (
        patch("streaming.consumer.requests.get") as mock_get,
        patch("streaming.consumer.merge_stations") as mock_merge,
    ):
        insert_missing_stations(client, stations)

    client.query.assert_called_once()
    mock_get.assert_not_called()
    mock_merge.assert_not_called()


def test_insert_missing_stations_new(monkeypatch):
    """Missing stations should be registered using API metadata."""
    from streaming.consumer import insert_missing_stations

    monkeypatch.setenv("GCP_PROJECT_ID", "test-project")
    monkeypatch.setenv("BIGQUERY_DATASET", "test_dataset")

    client = MagicMock()
    client.query.return_value.result.return_value = []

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

    with (
        patch("streaming.consumer.requests.get") as mock_get,
        patch("streaming.consumer.merge_stations") as mock_merge,
    ):
        mock_get.return_value.json.return_value = metadata

        insert_missing_stations(client, [{"station_id": 123}])

    client.query.assert_called_once()
    mock_get.assert_called_once()

    mock_merge.assert_called_once_with(
        client,
        [
            {
                "station_id": 123,
                "station_code": "123",
                "name": "Test Paris Station",
                "latitude": 48.8566,
                "longitude": 2.3522,
                "capacity": 20,
            }
        ],
    )


def test_handle_snapshot_success():
    """Acknowledge a message after successful BigQuery processing."""
    from streaming.consumer import handle_snapshot

    channel = MagicMock()
    method = MagicMock()
    method.delivery_tag = 42

    client = MagicMock()

    snapshot = {
        "observed_at": "2026-11-23T17:30:00Z",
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

    with (
        patch("streaming.consumer.insert_missing_stations") as mock_stations,
        patch("streaming.consumer.merge_observations") as mock_merge,
    ):
        mock_merge.return_value = 1

        handle_snapshot(channel, method, None, body, client)

    mock_stations.assert_called_once_with(
        client, snapshot["stations"]
    )

    mock_merge.assert_called_once_with(
        client, prepare_observations(snapshot)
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
        "observed_at": "2026-11-23T17:30:00Z",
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

    with (
        patch("streaming.consumer.insert_missing_stations"),
        patch(
            "streaming.consumer.merge_observations",
            side_effect=ServiceUnavailable("BigQuery unavailable"),
        ),
    ):
        handle_snapshot(channel, method, None, body, client)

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

    with (
        patch("streaming.consumer.insert_missing_stations") as mock_stations,
        patch("streaming.consumer.merge_observations") as mock_merge,
    ):
        handle_snapshot(channel, method, None, body, client)

    channel.basic_nack.assert_called_once_with(
        delivery_tag=44,
        requeue=False,
    )

    channel.basic_ack.assert_not_called()
    client.query.assert_not_called()
    mock_stations.assert_not_called()
    mock_merge.assert_not_called()


