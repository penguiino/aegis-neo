"""Independent validation of the deterministic physical assessment."""

from dataclasses import dataclass
import math
from typing import Any

from aegis_neo.assessment import Assessment, AssessmentValue, ValueRange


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
    """Compare finite numeric results using a relative tolerance."""
    if not math.isfinite(actual) or not math.isfinite(expected):
        return False
    scale = max(abs(expected), 1.0)
    return abs(actual - expected) <= scale * relative_tolerance


def _finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _range(value: Any) -> tuple[float, float] | None:
    if isinstance(value, ValueRange):
        minimum, maximum = value.minimum, value.maximum
    elif isinstance(value, dict) and "minimum" in value and "maximum" in value:
        minimum, maximum = value["minimum"], value["maximum"]
    else:
        return None
    if not _finite_number(minimum) or not _finite_number(maximum):
        return None
    return float(minimum), float(maximum)


def _scalar(value: Any) -> float | None:
    if not _finite_number(value):
        return None
    return float(value)


def _assessment_values(assessment: Assessment | dict[str, Any]) -> dict[str, Any]:
    if isinstance(assessment, Assessment):
        return assessment.values
    if isinstance(assessment, dict) and isinstance(assessment.get("values"), dict):
        return assessment["values"]
    return {}


def _field(value: Any, name: str, default: Any = None) -> Any:
    if isinstance(value, AssessmentValue):
        return getattr(value, name, default)
    if isinstance(value, dict):
        return value.get(name, default)
    return default


def _value_record(assessment: Assessment | dict[str, Any], name: str) -> Any:
    return _assessment_values(assessment).get(name)


def _record_value(assessment: Assessment | dict[str, Any], name: str) -> Any:
    return _field(_value_record(assessment, name), "value")


def _add(results: list[CheckResult], name: str, passed: bool, message: str) -> None:
    results.append(CheckResult(name=name, passed=passed, message=message))


def _check_required_values(assessment: Assessment | dict[str, Any]) -> list[CheckResult]:
    results: list[CheckResult] = []
    values = _assessment_values(assessment)
    required = {
        "diameter", "density", "relative_velocity", "volume", "mass", "kinetic_energy"
    }
    missing = sorted(required - set(values))
    _add(
        results,
        "required_values",
        not missing,
        "All required assessment values are present."
        if not missing else f"Missing required assessment values: {', '.join(missing)}.",
    )
    return results


def _check_structure(assessment: Assessment | dict[str, Any]) -> list[CheckResult]:
    results: list[CheckResult] = []
    values = _assessment_values(assessment)
    expected = {
        "diameter": ("m", "observation", "NASA NEO API", []),
        "density": ("kg/m³", "assumption", "Aegis screening assumption", []),
        "relative_velocity": ("km/s", "observation", "NASA NEO API", []),
        "volume": ("m³", "derived", "Aegis sphere_volume_range()", ["diameter"]),
        "mass": ("kg", "derived", "Aegis asteroid_mass_range()", ["volume", "density"]),
        "kinetic_energy": ("J", "derived", "Aegis kinetic_energy_range()", ["mass", "relative_velocity"]),
    }

    for name, (unit, value_type, source, dependencies) in expected.items():
        record = values.get(name)
        if record is None:
            continue
        actual = (
            _field(record, "unit"),
            _field(record, "value_type"),
            _field(record, "source"),
            _field(record, "depends_on", []),
        )
        passed = actual == (unit, value_type, source, dependencies)
        _add(
            results,
            f"provenance:{name}",
            passed,
            f"{name} metadata is valid."
            if passed else f"{name} metadata mismatch: expected unit/type/source/dependencies "
            f"{(unit, value_type, source, dependencies)}, got {actual}.",
        )

    for name, record in values.items():
        value = _field(record, "value")
        if isinstance(value, (ValueRange, dict)):
            numeric_range = _range(value)
            passed = numeric_range is not None and numeric_range[0] <= numeric_range[1]
            if numeric_range is not None and name in {"diameter", "density"}:
                passed = passed and numeric_range[0] > 0
            _add(results, f"range:{name}", passed,
                 f"{name} range is finite, ordered, and valid." if passed
                 else f"{name} must have a finite, ordered, positive range where applicable.")
        else:
            numeric = _scalar(value)
            passed = numeric is not None and (numeric > 0 if name == "relative_velocity" else True)
            _add(results, f"value:{name}", passed,
                 f"{name} is a finite valid scalar." if passed
                 else f"{name} must be a finite valid scalar.")

    # Validate dependency references independently of Assessment's helper methods.
    for name, record in values.items():
        dependencies = _field(record, "depends_on", [])
        if not isinstance(dependencies, list):
            passed = False
            message = f"{name} dependencies must be a list."
        else:
            missing = [dependency for dependency in dependencies if dependency not in values]
            passed = not missing
            message = (f"{name} dependencies exist." if passed else
                       f"{name} depends on missing values: {', '.join(missing)}.")
        _add(results, f"dependencies:{name}", passed, message)

    structural_failures = [result for result in results if not result.passed]
    _add(
        results,
        "structure",
        not structural_failures,
        "Assessment structure and provenance are valid."
        if not structural_failures
        else f"Assessment has {len(structural_failures)} structural/provenance issue(s).",
    )
    return results


def check_volume(assessment: Assessment | dict[str, Any]) -> list[CheckResult]:
    """Recompute sphere volume using V = (pi / 6) * d^3."""
    diameter = _range(_record_value(assessment, "diameter"))
    volume = _range(_record_value(assessment, "volume"))
    if diameter is None or volume is None:
        return [CheckResult("volume", False, "Cannot verify volume: diameter or volume is missing/invalid.")]
    expected = (math.pi * diameter[0] ** 3 / 6.0, math.pi * diameter[1] ** 3 / 6.0)
    passed = values_match(volume[0], expected[0]) and values_match(volume[1], expected[1])
    return [CheckResult("volume", passed,
        "Volume independently recalculated successfully." if passed else
        f"Volume mismatch: independent result {expected[0]} - {expected[1]}, got {volume[0]} - {volume[1]}.")]


def check_mass(assessment: Assessment | dict[str, Any]) -> list[CheckResult]:
    """Recompute mass directly from volume × density, without science.py."""
    volume = _range(_record_value(assessment, "volume"))
    density = _range(_record_value(assessment, "density"))
    mass = _range(_record_value(assessment, "mass"))
    if volume is None or density is None or mass is None:
        return [CheckResult("mass", False, "Cannot verify mass: volume, density, or mass is missing/invalid.")]
    expected = (volume[0] * density[0], volume[1] * density[1])
    passed = values_match(mass[0], expected[0]) and values_match(mass[1], expected[1])
    return [CheckResult("mass", passed,
        "Mass independently recalculated successfully." if passed else
        f"Mass mismatch: independent result {expected[0]} - {expected[1]}, got {mass[0]} - {mass[1]}.")]


def check_kinetic_energy(assessment: Assessment | dict[str, Any]) -> list[CheckResult]:
    """Recompute E = ½mv² after explicitly converting km/s to m/s."""
    mass = _range(_record_value(assessment, "mass"))
    velocity = _scalar(_record_value(assessment, "relative_velocity"))
    energy = _range(_record_value(assessment, "kinetic_energy"))
    if mass is None or velocity is None or energy is None:
        return [CheckResult("kinetic_energy", False, "Cannot verify kinetic energy: mass, velocity, or energy is missing/invalid.")]
    velocity_m_s = velocity * 1000.0
    expected = (0.5 * mass[0] * velocity_m_s ** 2, 0.5 * mass[1] * velocity_m_s ** 2)
    passed = values_match(energy[0], expected[0]) and values_match(energy[1], expected[1])
    return [CheckResult("kinetic_energy", passed,
        "Kinetic energy independently recalculated successfully." if passed else
        f"Kinetic-energy mismatch: independent result {expected[0]} - {expected[1]}, got {energy[0]} - {energy[1]}.")]


def check_assessment(assessment: Assessment | dict[str, Any]) -> list[CheckResult]:
    """Run structural, provenance, dependency, and independent arithmetic checks."""
    if not isinstance(assessment, (Assessment, dict)):
        return [CheckResult("assessment", False, "Assessment must be an Assessment object or serialized assessment dictionary.")]
    results = _check_required_values(assessment)
    if any(not result.passed for result in results):
        return results
    results.extend(_check_structure(assessment))
    results.extend(check_volume(assessment))
    results.extend(check_mass(assessment))
    results.extend(check_kinetic_energy(assessment))
    return results
