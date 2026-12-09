import json
from datetime import datetime
from unittest.mock import Mock, patch

from streaming.producer import (
    create_snapshot,
    fetch_station_status,
    publish_snapshot,
)


def test_create_snapshot():
    stations = [
        {"station_id": 123, "num_bikes_available": 5},
        {"station_id": 456, "num_bikes_available": 10},
    ]

    snapshot = create_snapshot(stations)

    assert set(snapshot.keys()) == {"observed_at", "stations"}
    assert snapshot["stations"] == stations
    assert len(snapshot["stations"]) == 2
    assert datetime.fromisoformat(snapshot["observed_at"]).tzinfo is not None



def test_fetch_station_status():
    # Arrange: create a fake Vélib' API response
    fake_stations = [
        {"station_id": 123, "num_bikes_available": 5},
        {"station_id": 456, "num_bikes_available": 10},
    ]

    mock_response = Mock()
    mock_response.json.return_value = {
        "data": {"stations": fake_stations}
    }

    # Act: replace the real API request with our mock
    with patch("streaming.producer.requests.get", return_value=mock_response) as mock_get:
        stations = fetch_station_status()

    # Assert: verify the results
    assert stations == fake_stations
    mock_response.raise_for_status.assert_called_once()
    mock_get.assert_called_once()



def test_publish_snapshot(monkeypatch):
    # Isolate the test from local RabbitMQ configuration
    monkeypatch.setenv("RABBITMQ_USER", "test-user")
    monkeypatch.setenv("RABBITMQ_PASSWORD", "test-only")
    monkeypatch.setenv("RABBITMQ_HOST", "localhost")
    monkeypatch.setenv("RABBITMQ_PORT", "5672")

    # Arrange: prepare a sample snapshot
    snapshot = {
        "observed_at": "2026-11-23T14:00:00+00:00",
        "source": "live",
        "stations": [
            {"station_id": 123, "num_bikes_available": 5}
        ],
    }

    # Prevent loading local settings and establishing a real connection
    with (
        patch("streaming.producer.load_dotenv"),
        patch("streaming.producer.pika.BlockingConnection") as mock_connect,
    ):
        mock_connection = mock_connect.return_value
        mock_channel = mock_connection.channel.return_value

        # Act: publish the snapshot
        publish_snapshot(snapshot)

        # Assert: check the queue configuration
        mock_channel.queue_declare.assert_called_once_with(
            queue="velib_snapshots",
            durable=True,
        )

        # Check that exactly one message was published
        mock_channel.basic_publish.assert_called_once()

        # Inspect the published message
        publish_args = mock_channel.basic_publish.call_args.kwargs

        assert publish_args["exchange"] == ""
        assert publish_args["routing_key"] == "velib_snapshots"

        published_data = json.loads(publish_args["body"])
        assert published_data == snapshot

        # Verify the connection was closed
        mock_connection.close.assert_called_once()
