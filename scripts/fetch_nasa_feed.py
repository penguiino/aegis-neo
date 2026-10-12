"""Manual smoke test: fetch a NASA feed and print a sample asteroid."""

import os
from datetime import date

from aegis_neo.models import asteroid_from_nasa
from aegis_neo.nasa import get_feed


def main() -> None:
    api_key = os.environ.get("NASA_API_KEY")
    if not api_key:
        raise SystemExit("Set NASA_API_KEY in your environment before running this script.")

    today = date.today().isoformat()
    feed = get_feed(api_key=api_key, start_date=today, end_date=today)
    asteroids = feed["near_earth_objects"].get(today, [])

    print(f"Asteroids returned for {today}: {len(asteroids)}")
    if asteroids:
        asteroid = asteroid_from_nasa(asteroids[0])
        approach = asteroid.close_approach_data[0] if asteroid.close_approach_data else None
        print(asteroid)
        if approach:
            print(f"Miss distance: {approach.miss_distance.kilometers} km")
            print(f"Relative velocity: {approach.relative_velocity.kilometers_per_second} km/s")


if __name__ == "__main__":
    main()
