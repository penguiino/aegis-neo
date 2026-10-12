import copy

import pytest

from aegis_neo.models import asteroid_from_nasa
from aegis_neo.workflow import process_asteroid


def test_workflow_uses_earliest_approach(asteroid_data):
    later = copy.deepcopy(asteroid_data["close_approach_data"][0])
    later["close_approach_date"] = "2027-10-07"
    later["close_approach_date_full"] = "2027-Oct-07 04:47"
    later["relative_velocity"]["kilometers_per_second"] = "100"
    asteroid_data["close_approach_data"].append(later)
    asteroid = asteroid_from_nasa(asteroid_data)

    result = process_asteroid(asteroid, 2000, 3500)

    assert result["assessment"].get("relative_velocity").value == pytest.approx(22.4570616813)


def test_analyze_asteroid_without_approach_data_raises_value_error(asteroid_data):
    asteroid_data["close_approach_data"] = []
    asteroid = asteroid_from_nasa(asteroid_data)

    with pytest.raises(ValueError, match="no close-approach data"):
        process_asteroid(asteroid, 2000, 3500)
