import pytest
from pydantic import ValidationError

from aegis_neo.models import Asteroid, asteroid_from_nasa


def test_asteroid_from_nasa_converts_numeric_strings(asteroid_data):
    asteroid = asteroid_from_nasa(asteroid_data)

    assert asteroid.id == "3014117"
    assert asteroid.estimated_diameter.estimated_diameter_min == pytest.approx(240.1900301154)
    assert asteroid.close_approach_data[0].miss_distance.kilometers == pytest.approx(59595365.151101801)
    assert asteroid.close_approach_data[0].relative_velocity.kilometers_per_second == pytest.approx(22.4570616813)


def test_asteroid_model_rejects_missing_required_fields(asteroid_data):
    del asteroid_data["name"]

    with pytest.raises((ValidationError, KeyError)):
        asteroid_from_nasa(asteroid_data)


def test_asteroid_model_rejects_invalid_close_approach(asteroid_data):
    asteroid_data["close_approach_data"][0]["orbiting_body"] = None

    with pytest.raises(ValidationError):
        asteroid_from_nasa(asteroid_data)
