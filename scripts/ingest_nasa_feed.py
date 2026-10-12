"""Manually fetch today's NASA feed and store it in aegis.db."""

import os
import sqlite3
from datetime import date
from pathlib import Path

from aegis_neo.database import create_database, get_asteroids
from aegis_neo.ingestion import ingest_feed
from aegis_neo.nasa import get_feed


def main() -> None:
    api_key = os.environ.get("NASA_API_KEY")
    if not api_key:
        raise SystemExit("Set NASA_API_KEY in your environment before running this script.")

    today = date.today().isoformat()
    feed = get_feed(api_key=api_key, start_date=today, end_date=today)
    database_path = Path("aegis.db")

    with sqlite3.connect(database_path) as connection:
        create_database(connection)
        ingest_feed(feed, connection)
        print(f"Stored approach rows: {len(get_asteroids(connection))}")
        print(f"Database: {database_path.resolve()}")


if __name__ == "__main__":
    main()
