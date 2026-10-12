import sqlite3

from aegis_neo.database import save_asteroid
from aegis_neo.models import asteroid_from_nasa


def ingest_feed(feed: dict, connection: sqlite3.Connection) -> None:
    """Validate and store every asteroid in a NASA NEO feed response."""
    asteroids_by_date = feed["near_earth_objects"]

    for asteroids in asteroids_by_date.values():
        for asteroid_data in asteroids:
            asteroid = asteroid_from_nasa(asteroid_data)
            save_asteroid(connection, asteroid)
