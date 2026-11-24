from unittest.mock import MagicMock, patch

import pytest
from google.api_core.exceptions import ServiceUnavailable

from database.bigquery_writer import (
    insert_missing_stations,
    write_snapshot,
)


def test_insert_missing_stations_existing(monkeypatch):
    """Existing stations should not trigger an API request or insertion."""
    monkeypatch.setenv("GCP_PROJECT_ID", "test-project")
    monkeypatch.setenv("BIGQUERY_DATASET", "test_dataset")

    client = MagicMock()

    client.query.return_value.result.return_value = [
        MagicMock(station_id=123)
    ]

    stations = [{"station_id": 123}]

    with (
        patch("database.bigquery_writer.requests.get") as mock_get,
        patch("database.bigquery_writer.merge_stations") as mock_merge,
    ):
        insert_missing_stations(client, stations)

    client.query.assert_called_once()
    mock_get.assert_not_called()
    mock_merge.assert_not_called()


def test_insert_missing_stations_new(monkeypatch):
    """Missing stations should be registered using API metadata."""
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
        patch("database.bigquery_writer.requests.get") as mock_get,
        patch("database.bigquery_writer.merge_stations") as mock_merge,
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


def test_write_snapshot_success():
    """Register stations and return the number of inserted observations."""
    client = MagicMock()

    stations = [{"station_id": 123}]
    rows = [{"station_id": 123, "source": "live"}]

    with (
        patch(
            "database.bigquery_writer.insert_missing_stations"
        ) as mock_stations,
        patch(
            "database.bigquery_writer.merge_observations"
        ) as mock_merge,
    ):
        mock_merge.return_value = 1

        inserted = write_snapshot(client, stations, rows)

    mock_stations.assert_called_once_with(client, stations)
    mock_merge.assert_called_once_with(client, rows)

    assert inserted == 1



def test_write_snapshot_station_failure():
    """Do not write observations if station registration fails."""
    client = MagicMock()

    stations = [{"station_id": 123}]
    rows = [{"station_id": 123, "source": "live"}]

    with (
        patch(
            "database.bigquery_writer.insert_missing_stations",
            side_effect=ServiceUnavailable("BigQuery unavailable"),
        ) as mock_stations,
        patch(
            "database.bigquery_writer.merge_observations"
        ) as mock_merge,
        pytest.raises(ServiceUnavailable),
    ):
        write_snapshot(client, stations, rows)

    mock_stations.assert_called_once_with(client, stations)
    mock_merge.assert_not_called()