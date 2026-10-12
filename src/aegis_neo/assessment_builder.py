from aegis_neo.assessment import Assessment, AssessmentValue, ValueRange
from aegis_neo.models import Asteroid, CloseApproach
from aegis_neo.science import (
    sphere_volume_range,
    asteroid_mass_range,
    kinetic_energy_range,
)


def build_assessment(
    asteroid: Asteroid,
    approach: CloseApproach,
    density_min_kg_m3: float,
    density_max_kg_m3: float,
) -> Assessment:
    diameter = AssessmentValue(
        name="diameter",
        value=ValueRange(
            minimum=asteroid.estimated_diameter.estimated_diameter_min,
            maximum=asteroid.estimated_diameter.estimated_diameter_max,
        ),
        unit="m",
        value_type="observation",
        source="NASA NEO API",
    )

    density = AssessmentValue(
        name="density",
        value=ValueRange(
            minimum=density_min_kg_m3,
            maximum=density_max_kg_m3,
        ),
        unit="kg/m³",
        value_type="assumption",
        source="Aegis screening assumption",
    )

    velocity = AssessmentValue(
        name="relative_velocity",
        value=approach.relative_velocity.kilometers_per_second,
        unit="km/s",
        value_type="observation",
        source="NASA NEO API",
    )

    volume_min, volume_max = sphere_volume_range(
        diameter.value.minimum,
        diameter.value.maximum,
    )

    volume = AssessmentValue(
        name="volume",
        value=ValueRange(
            minimum=volume_min,
            maximum=volume_max,
        ),
        unit="m³",
        value_type="derived",
        source="Aegis sphere_volume_range()",
        depends_on=["diameter"],
    )

    mass_min, mass_max = asteroid_mass_range(
        volume.value.minimum,
        volume.value.maximum,
        density.value.minimum,
        density.value.maximum,
    )

    mass = AssessmentValue(
        name="mass",
        value=ValueRange(
            minimum=mass_min,
            maximum=mass_max,
        ),
        unit="kg",
        value_type="derived",
        source="Aegis asteroid_mass_range()",
        depends_on=["volume", "density"],
    )

    energy_min, energy_max = kinetic_energy_range(
        mass.value.minimum,
        mass.value.maximum,
        velocity.value,
    )

    kinetic_energy = AssessmentValue(
        name="kinetic_energy",
        value=ValueRange(
            minimum=energy_min,
            maximum=energy_max,
        ),
        unit="J",
        value_type="derived",
        source="Aegis kinetic_energy_range()",
        depends_on=["mass", "relative_velocity"],
    )

    assessment = Assessment()

    for value in (
        diameter,
        density,
        velocity,
        volume,
        mass,
        kinetic_energy,
    ):
        assessment.add(value)

    return assessment
