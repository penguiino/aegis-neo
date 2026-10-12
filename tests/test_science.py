import math

import pytest

from aegis_neo.science import (
    asteroid_mass_kg,
    asteroid_mass_range,
    kinetic_energy_joules,
    kinetic_energy_range,
    kilometers_to_au,
    sphere_volume,
    sphere_volume_range,
    travel_time_hours,
)


def test_kilometers_to_au():
    assert kilometers_to_au(149597870.7) == pytest.approx(1.0, rel=1e-6)


def test_travel_time_hours():
    assert travel_time_hours(3600, 1) == pytest.approx(1.0)


def test_sphere_volume_uses_sphere_formula():
    assert sphere_volume(2) == pytest.approx((4 / 3) * math.pi)


def test_volume_range_is_ordered():
    minimum, maximum = sphere_volume_range(2, 4)
    assert minimum == pytest.approx((4 / 3) * math.pi)
    assert maximum == pytest.approx((4 / 3) * math.pi * 8)
    assert minimum < maximum


def test_mass_and_energy_ranges():
    assert asteroid_mass_kg(10, 3000) == 30000
    assert asteroid_mass_range(10, 20, 2000, 3500) == (20000, 70000)
    assert kinetic_energy_joules(2, 1) == 1_000_000
    assert kinetic_energy_range(2, 4, 1) == (1_000_000, 2_000_000)
