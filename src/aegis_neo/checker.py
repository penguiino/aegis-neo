from dataclasses import dataclass

from aegis_neo.assessment import Assessment
from aegis_neo.science import (
    asteroid_mass_range,
    kinetic_energy_range,
    sphere_volume_range,
)


@dataclass
class CheckResult:
    name: str
    passed: bool
    message: str


def values_match(
    actual: float,
    expected: float,
    relative_tolerance: float = 1e-9,
) -> bool:
    return abs(actual - expected) <= abs(expected) * relative_tolerance

def check_mass(assessment: Assessment) -> list[CheckResult]:
    results = []

    volume = assessment.get("volume")
    density = assessment.get("density")
    mass = assessment.get("mass")

    expected_min, expected_max = asteroid_mass_range(
        volume.value.minimum,
        volume.value.maximum,
        density.value.minimum,
        density.value.maximum,
    )

    passed = (
        values_match(mass.value.minimum, expected_min)
        and values_match(mass.value.maximum, expected_max)
    )

    results.append(
        CheckResult(
            name="mass",
            passed=passed,
            message=(
                "Mass calculation is valid."
                if passed
                else (
                    f"Mass mismatch: expected "
                    f"{expected_min} - {expected_max}, "
                    f"got "
                    f"{mass.value.minimum} - "
                    f"{mass.value.maximum}"
                )
            ),
        )
    )

    return results

def check_volume(assessment: Assessment) -> list[CheckResult]:
    results = []

    diameter = assessment.get("diameter")
    volume = assessment.get("volume")

    expected_min, expected_max = sphere_volume_range(
        diameter.value.minimum,
        diameter.value.maximum,
    )

    passed = (
        values_match(volume.value.minimum, expected_min)
        and values_match(volume.value.maximum, expected_max)
    )

    results.append(
        CheckResult(
            name="volume",
            passed=passed,
            message=(
                "Volume calculation is valid."
                if passed
                else (
                    f"Volume mismatch: expected "
                    f"{expected_min} - {expected_max}, "
                    f"got "
                    f"{volume.value.minimum} - "
                    f"{volume.value.maximum}"
                )
            ),
        )
    )

    return results


def check_kinetic_energy(assessment: Assessment) -> list[CheckResult]:
    results = []

    mass = assessment.get("mass")
    velocity = assessment.get("relative_velocity")
    kinetic_energy = assessment.get("kinetic_energy")

    expected_min, expected_max = kinetic_energy_range(
        mass.value.minimum,
        mass.value.maximum,
        velocity.value,
    )

    passed = (
        values_match(kinetic_energy.value.minimum, expected_min)
        and values_match(kinetic_energy.value.maximum, expected_max)
    )

    results.append(
        CheckResult(
            name="kinetic_energy",
            passed=passed,
            message=(
                "Kinetic energy calculation is valid."
                if passed
                else (
                    f"Kinetic energy mismatch: expected "
                    f"{expected_min} - {expected_max}, "
                    f"got "
                    f"{kinetic_energy.value.minimum} - "
                    f"{kinetic_energy.value.maximum}"
                )
            ),
        )
    )

    return results


def check_assessment(assessment: Assessment) -> list[CheckResult]:
    results = []

    structure_errors = assessment.validate_structure()

    for error in structure_errors:
        results.append(
            CheckResult(
                name="structure",
                passed=False,
                message=error,
            )
        )

    dependency_errors = assessment.validate_dependencies()

    for error in dependency_errors:
        results.append(
            CheckResult(
                name="dependencies",
                passed=False,
                message=error,
            )
        )

    results.extend(check_volume(assessment))
    results.extend(check_mass(assessment))
    results.extend(check_kinetic_energy(assessment))

    return results
