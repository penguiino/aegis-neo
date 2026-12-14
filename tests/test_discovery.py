import sqlite3

import pytest

from aegis_neo.database import (
    create_database,
    create_investigation,
    get_all_asteroid_rows,
    get_investigation,
)
from aegis_neo.discovery import DiscoveryRunner
from tests.conftest import make_asteroid_data


@pytest.fixture
def connection():
    connection = sqlite3.connect(":memory:")
    create_database(connection)
    yield connection
    connection.close()


def make_feed(*asteroids):
    return {
        "near_earth_objects": {
            "2026-10-07": list(asteroids),
        }
    }


def configure_feed(monkeypatch, feed):
    calls = {}

    def fake_get_feed(api_key, start_date, end_date):
        calls["request"] = (api_key, start_date, end_date)
        return feed

    monkeypatch.setattr("aegis_neo.discovery.get_feed", fake_get_feed)
    return calls


def test_discovery_creates_investigation_for_analyze_candidate(
    connection, monkeypatch, asteroid_data
):
    configure_feed(monkeypatch, make_feed(asteroid_data))

    summary = DiscoveryRunner(connection).run(
        "test-key", "2026-10-07", "2026-10-07"
    )

    investigation = get_investigation(connection, asteroid_data["id"])
    assert summary.asteroids_processed == 1
    assert summary.analyze_count == 1
    assert summary.archive_count == 0
    assert summary.investigations_created == 1
    assert summary.investigations_existing == 0
    assert investigation is not None
    assert investigation[1] == asteroid_data["id"]
    assert investigation[4] == "ANALYZE"


def test_discovery_does_not_create_investigation_for_archive(
    connection, monkeypatch
):
    asteroid_data = make_asteroid_data(hazardous=False, sentry=False)
    configure_feed(monkeypatch, make_feed(asteroid_data))

    summary = DiscoveryRunner(connection).run(
        "test-key", "2026-10-07", "2026-10-07"
    )

    assert summary.archive_count == 1
    assert summary.investigations_created == 0
    assert get_investigation(connection, asteroid_data["id"]) is None


def test_discovery_skips_existing_investigation(
    connection, monkeypatch, asteroid_data
):
    create_investigation(
        connection, "existing-id", asteroid_data["id"], "1998 SL36",
        "ANALYZE", "NASA_PHA_TRUE",
    )
    configure_feed(monkeypatch, make_feed(asteroid_data))

    summary = DiscoveryRunner(connection).run(
        "test-key", "2026-10-07", "2026-10-07"
    )

    assert summary.investigations_created == 0
    assert summary.investigations_existing == 1
    assert get_investigation(connection, asteroid_data["id"])[0] == "existing-id"


def test_repeated_discovery_run_does_not_create_duplicate(
    connection, monkeypatch, asteroid_data
):
    configure_feed(monkeypatch, make_feed(asteroid_data))
    runner = DiscoveryRunner(connection)

    first = runner.run("test-key", "2026-10-07", "2026-10-07")
    second = runner.run("test-key", "2026-10-07", "2026-10-07")

    assert first.investigations_created == 1
    assert second.investigations_created == 0
    assert second.investigations_existing == 1


def test_discovery_processes_multiple_asteroids(
    connection, monkeypatch, asteroid_data
):
    archived = make_asteroid_data(
        asteroid_id="999", hazardous=False, sentry=False
    )
    analyzed = make_asteroid_data(
        asteroid_id="1000", hazardous=False, sentry=True
    )
    configure_feed(monkeypatch, make_feed(asteroid_data, archived, analyzed))

    summary = DiscoveryRunner(connection).run(
        "test-key", "2026-10-07", "2026-10-07"
    )

    assert summary.asteroids_processed == 3
    assert summary.analyze_count == 2
    assert summary.archive_count == 1
    assert summary.investigations_created == 2


def test_discovery_handles_empty_feed(connection, monkeypatch):
    configure_feed(monkeypatch, make_feed())

    summary = DiscoveryRunner(connection).run(
        "test-key", "2026-10-07", "2026-10-07"
    )

    assert summary.asteroids_processed == 0
    assert summary.analyze_count == 0
    assert summary.archive_count == 0
    assert summary.investigations_created == 0


def test_nasa_failure_propagates(connection, monkeypatch):
    def fail(*args):
        raise RuntimeError("NASA unavailable")

    monkeypatch.setattr("aegis_neo.discovery.get_feed", fail)

    with pytest.raises(RuntimeError, match="NASA unavailable"):
        DiscoveryRunner(connection).run(
            "test-key", "2026-10-07", "2026-10-07"
        )

    assert get_all_asteroid_rows(connection) == []


def test_ingestion_failure_propagates(connection, monkeypatch, asteroid_data):
    configure_feed(monkeypatch, make_feed(asteroid_data))

    def fail(*args):
        raise RuntimeError("ingestion failed")

    monkeypatch.setattr("aegis_neo.discovery.ingest_feed", fail)

    with pytest.raises(RuntimeError, match="ingestion failed"):
        DiscoveryRunner(connection).run(
            "test-key", "2026-10-07", "2026-10-07"
        )

    assert get_all_asteroid_rows(connection) == []
