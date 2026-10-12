from collections import defaultdict

from aegis_neo.models import (
    Asteroid,
    CloseApproach,
    DiameterRange,
    MissDistance,
    RelativeVelocity,
)


def asteroid_from_database_row(row: tuple) -> Asteroid:
    """Reconstruct an asteroid from one database close-approach row."""
    (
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
        orbiting_body,
    ) = row

    return Asteroid(
        id=str(asteroid_id),
        name=name,
        absolute_magnitude_h=absolute_magnitude_h,
        is_potentially_hazardous_asteroid=bool(is_potentially_hazardous),
        is_sentry_object=bool(is_sentry),
        estimated_diameter=DiameterRange(
            estimated_diameter_min=diameter_min_m,
            estimated_diameter_max=diameter_max_m,
        ),
        close_approach_data=[
            CloseApproach(
                close_approach_date=approach_date,
                close_approach_date_full=approach_date_full,
                epoch_date_close_approach=epoch_date_close_approach,
                miss_distance=MissDistance(
                    kilometers=miss_distance_km,
                    astronomical=miss_distance_au,
                    lunar=miss_distance_lunar,
                ),
                relative_velocity=RelativeVelocity(
                    kilometers_per_hour=relative_velocity_km_h,
                    kilometers_per_second=relative_velocity_km_s,
                    miles_per_hour=relative_velocity_mph,
                ),
                orbiting_body=orbiting_body,
            )
        ],
    )


def asteroids_from_database_rows(rows: list[tuple]) -> list[Asteroid]:
    """Group rows by asteroid ID so each returned asteroid keeps all approaches."""
    grouped_rows: dict[str, list[tuple]] = defaultdict(list)

    for row in rows:
        grouped_rows[str(row[0])].append(row)

    asteroids = []
    for asteroid_rows in grouped_rows.values():
        # Rows are expected in chronological order from database.py, but sort
        # here too so this helper is deterministic when called directly.
        asteroid_rows.sort(key=lambda row: row[7])
        first_asteroid = asteroid_from_database_row(asteroid_rows[0])
        first_asteroid.close_approach_data = [
            asteroid_from_database_row(row).close_approach_data[0]
            for row in asteroid_rows
        ]
        asteroids.append(first_asteroid)

    return asteroids
