from aegis_neo.assessment_builder import build_assessment
from aegis_neo.checker import check_assessment


def build_sample_assessment(asteroid):
    return build_assessment(
        asteroid=asteroid,
        approach=asteroid.close_approach_data[0],
        density_min_kg_m3=2000,
        density_max_kg_m3=3500,
    )


def test_built_assessment_has_expected_provenance(asteroid):
    assessment = build_sample_assessment(asteroid)

    assert assessment.get("diameter").value_type == "observation"
    assert assessment.get("diameter").source == "NASA NEO API"
    assert assessment.get("density").value_type == "assumption"
    assert assessment.get("volume").depends_on == ["diameter"]
    assert assessment.get("mass").depends_on == ["volume", "density"]
    assert assessment.get("kinetic_energy").depends_on == ["mass", "relative_velocity"]
    assert assessment.validate_structure() == []
    assert assessment.validate_dependencies() == []


def test_valid_assessment_passes_all_checks(asteroid):
    assessment = build_sample_assessment(asteroid)

    results = check_assessment(assessment)

    assert results
    assert all(result.passed for result in results)


def test_invalid_range_is_reported(asteroid):
    assessment = build_sample_assessment(asteroid)
    assessment.get("diameter").value.minimum = 600

    results = check_assessment(assessment)

    assert any(not result.passed and result.name == "structure" for result in results)


def test_missing_dependency_is_reported(asteroid):
    assessment = build_sample_assessment(asteroid)
    assessment.get("volume").depends_on = []

    errors = assessment.validate_structure()

    assert any("volume is derived but has no dependencies" in error for error in errors)


def test_unknown_dependency_is_reported(asteroid):
    assessment = build_sample_assessment(asteroid)
    assessment.get("volume").depends_on = ["unknown_value"]

    errors = assessment.validate_dependencies()

    assert any("depends on missing value" in error for error in errors)


def test_checker_detects_corrupted_energy(asteroid):
    assessment = build_sample_assessment(asteroid)
    assessment.get("kinetic_energy").value.minimum *= 2

    results = check_assessment(assessment)

    assert any(
        result.name == "kinetic_energy" and not result.passed
        for result in results
    )
