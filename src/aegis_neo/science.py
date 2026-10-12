import math

from astropy import units as u

def kilometers_to_au(kilometers: float) -> float:
    distance = kilometers * u.km
    return distance.to(u.au).value

def travel_time_hours(distance_km: float, velocity_km_s: float) -> float:
    distance = distance_km * u.km
    velocity = velocity_km_s * u.km / u.s

    travel_time = distance / velocity

    return travel_time.to(u.hour).value

def sphere_volume(diameter_m: float) -> float:
    radius = diameter_m / 2
    volume = (4 / 3) * math.pi * radius**3

    return volume

def sphere_volume_range(
    diameter_min_m: float,
    diameter_max_m: float,
) -> tuple[float, float]:
    minimum_volume = sphere_volume(diameter_min_m)
    maximum_volume = sphere_volume(diameter_max_m)

    return minimum_volume, maximum_volume

def asteroid_mass_kg(volume_m3: float, density_kg_m3: float) -> float:
    return volume_m3 * density_kg_m3

def asteroid_mass_range(
    volume_min_m3: float,
    volume_max_m3: float,
    density_min_kg_m3: float,
    density_max_kg_m3: float,
) -> tuple[float, float]:
    minimum_mass = asteroid_mass_kg(
        volume_min_m3,
        density_min_kg_m3,
    )

    maximum_mass = asteroid_mass_kg(
        volume_max_m3,
        density_max_kg_m3,
    )

    return minimum_mass, maximum_mass

def kinetic_energy_joules(mass_kg: float, velocity_km_s: float) -> float:
    velocity_m_s = velocity_km_s * 1000
    return 0.5 * mass_kg * velocity_m_s**2

def kinetic_energy_range(
    mass_min_kg: float,
    mass_max_kg: float,
    velocity_km_s: float,
) -> tuple[float, float]:
    minimum_energy = kinetic_energy_joules(
        mass_min_kg,
        velocity_km_s,
    )

    maximum_energy = kinetic_energy_joules(
        mass_max_kg,
        velocity_km_s,
    )

    return minimum_energy, maximum_energy
