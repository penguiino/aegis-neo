import sqlite3

from aegis_neo.database import create_database, get_asteroids
from aegis_neo.ingestion import ingest_feed


def test_ingest_feed_stores_asteroids(asteroid_data):
    connection = sqlite3.connect(":memory:")
    create_database(connection)
    feed = {
        "near_earth_objects": {
            "2026-10-07": [asteroid_data],
        }
    }

    ingest_feed(feed, connection)

    rows = get_asteroids(connection)
    assert len(rows) == 1
    assert rows[0][0] == asteroid_data["id"]
    connection.close()


def test_ingest_feed_handles_empty_feed():
    connection = sqlite3.connect(":memory:")
    create_database(connection)

    ingest_feed({"near_earth_objects": {"2026-10-07": []}}, connection)

    assert get_asteroids(connection) == []
    connection.close()
