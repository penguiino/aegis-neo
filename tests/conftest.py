import pytest

from aegis_neo.models import asteroid_from_nasa


def make_asteroid_data(
    asteroid_id: str = "3014117",
    hazardous: bool = True,
    sentry: bool = False,
    approach_date: str = "2026-10-07",
) -> dict:
    return {
        "id": asteroid_id,
        "name": "(1998 SL36)",
        "absolute_magnitude_h": 20.22,
        "is_potentially_hazardous_asteroid": hazardous,
        "is_sentry_object": sentry,
        "estimated_diameter": {
            "meters": {
                "estimated_diameter_min": 240.1900301154,
                "estimated_diameter_max": 537.0812348557,
            }
        },
        "close_approach_data": [
            {
                "close_approach_date": approach_date,
                "close_approach_date_full": f"{approach_date} 04:47",
                "epoch_date_close_approach": 1791348420000,
                "miss_distance": {
                    "kilometers": "59595365.151101801",
                    "astronomical": "0.3983704123",
                    "lunar": "154.9660903847",
                },
                "relative_velocity": {
                    "kilometers_per_hour": "80845.42205263",
                    "kilometers_per_second": "22.4570616813",
                    "miles_per_hour": "50234.2012748689",
                },
                "orbiting_body": "Earth",
            }
        ],
    }


@pytest.fixture
def asteroid_data():
    return make_asteroid_data()


@pytest.fixture
def asteroid(asteroid_data):
    return asteroid_from_nasa(asteroid_data)
