import sqlite3

from aegis_neo.models import Asteroid


def create_database(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS asteroid_approaches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            asteroid_id TEXT NOT NULL,
            name TEXT NOT NULL,
            absolute_magnitude_h REAL NOT NULL,
            is_potentially_hazardous INTEGER NOT NULL,
            is_sentry INTEGER NOT NULL,
            diameter_min_m REAL NOT NULL,
            diameter_max_m REAL NOT NULL,
            approach_date TEXT NOT NULL,
            approach_date_full TEXT NOT NULL,
            epoch_date_close_approach INTEGER NOT NULL,
            miss_distance_km REAL NOT NULL,
            miss_distance_au REAL NOT NULL,
            miss_distance_lunar REAL NOT NULL,
            relative_velocity_km_h REAL NOT NULL,
            relative_velocity_km_s REAL NOT NULL,
            relative_velocity_mph REAL NOT NULL,
            orbiting_body TEXT NOT NULL,
            UNIQUE (asteroid_id, approach_date)
        )
        """
    )

    connection.commit()


def save_asteroid(
    connection: sqlite3.Connection,
    asteroid: Asteroid,
) -> None:
    for approach in asteroid.close_approach_data:
        connection.execute(
            """
            INSERT INTO asteroid_approaches (
                asteroid_id,
                name,
                absolute_magnitude_h,
                is_potentially_hazardous,
                is_sentry,
                diameter_min_m,
                diameter_max_m,
                approach_date,
                approach_date_full,
                epoch_date_close_approach,
                miss_distance_km,
                miss_distance_au,
                miss_distance_lunar,
                relative_velocity_km_h,
                relative_velocity_km_s,
                relative_velocity_mph,
                orbiting_body
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (asteroid_id, approach_date) DO UPDATE SET
                name = excluded.name,
                absolute_magnitude_h = excluded.absolute_magnitude_h,
                is_potentially_hazardous = excluded.is_potentially_hazardous,
                is_sentry = excluded.is_sentry,
                diameter_min_m = excluded.diameter_min_m,
                diameter_max_m = excluded.diameter_max_m,
                approach_date_full = excluded.approach_date_full,
                epoch_date_close_approach = excluded.epoch_date_close_approach,
                miss_distance_km = excluded.miss_distance_km,
                miss_distance_au = excluded.miss_distance_au,
                miss_distance_lunar = excluded.miss_distance_lunar,
                relative_velocity_km_h = excluded.relative_velocity_km_h,
                relative_velocity_km_s = excluded.relative_velocity_km_s,
                relative_velocity_mph = excluded.relative_velocity_mph,
                orbiting_body = excluded.orbiting_body
            """,
            (
                asteroid.id,
                asteroid.name,
                asteroid.absolute_magnitude_h,
                int(asteroid.is_potentially_hazardous_asteroid),
                int(asteroid.is_sentry_object),
                asteroid.estimated_diameter.estimated_diameter_min,
                asteroid.estimated_diameter.estimated_diameter_max,
                approach.close_approach_date,
                approach.close_approach_date_full,
                approach.epoch_date_close_approach,
                approach.miss_distance.kilometers,
                approach.miss_distance.astronomical,
                approach.miss_distance.lunar,
                approach.relative_velocity.kilometers_per_hour,
                approach.relative_velocity.kilometers_per_second,
                approach.relative_velocity.miles_per_hour,
                approach.orbiting_body,
            ),
        )

    connection.commit()


def get_asteroids(connection: sqlite3.Connection) -> list[tuple]:
    cursor = connection.execute(
        """
        SELECT
            asteroid_id,
            name,
            is_potentially_hazardous,
            diameter_min_m,
            diameter_max_m,
            approach_date,
            miss_distance_km,
            relative_velocity_km_s
        FROM asteroid_approaches
        ORDER BY asteroid_id, approach_date
        """
    )

    return cursor.fetchall()


def get_asteroid(
    connection: sqlite3.Connection,
    asteroid_id: str,
) -> tuple | None:
    cursor = connection.execute(
        """
        SELECT
            asteroid_id,
            name,
            absolute_magnitude_h,
            is_potentially_hazardous,
            is_sentry,
            diameter_min_m,
            diameter_max_m,
            approach_date,
            approach_date_full,
            epoch_date_close_approach,
            miss_distance_km,
            miss_distance_au,
            miss_distance_lunar,
            relative_velocity_km_h,
            relative_velocity_km_s,
            relative_velocity_mph,
            orbiting_body
        FROM asteroid_approaches
        WHERE asteroid_id = ?
        ORDER BY approach_date
        LIMIT 1
        """,
        (asteroid_id,),
    )

    return cursor.fetchone()

def get_all_asteroid_rows(
    connection: sqlite3.Connection,
) -> list[tuple]:
    cursor = connection.execute(
        """
        SELECT
            asteroid_id,
            name,
            absolute_magnitude_h,
            is_potentially_hazardous,
            is_sentry,
            diameter_min_m,
            diameter_max_m,
            approach_date,
            approach_date_full,
            epoch_date_close_approach,
            miss_distance_km,
            miss_distance_au,
            miss_distance_lunar,
            relative_velocity_km_h,
            relative_velocity_km_s,
            relative_velocity_mph,
            orbiting_body
        FROM asteroid_approaches
        ORDER BY asteroid_id, approach_date
        """
    )

    return cursor.fetchall()


def get_asteroid_rows(
    connection: sqlite3.Connection,
    asteroid_id: str,
) -> list[tuple]:
    """Return all stored close-approach rows for one asteroid."""
    cursor = connection.execute(
        """
        SELECT
            asteroid_id,
            name,
            absolute_magnitude_h,
            is_potentially_hazardous,
            is_sentry,
            diameter_min_m,
            diameter_max_m,
            approach_date,
            approach_date_full,
            epoch_date_close_approach,
            miss_distance_km,
            miss_distance_au,
            miss_distance_lunar,
            relative_velocity_km_h,
            relative_velocity_km_s,
            relative_velocity_mph,
            orbiting_body
        FROM asteroid_approaches
        WHERE asteroid_id = ?
        ORDER BY approach_date
        """,
        (asteroid_id,),
    )
    return cursor.fetchall()
