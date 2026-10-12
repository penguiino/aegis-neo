from aegis_neo.screening import screen_asteroid
from aegis_neo.workflow import process_asteroid


def test_potentially_hazardous_asteroid_is_analyzed(asteroid):
    result = screen_asteroid(asteroid)

    assert result.decision == "ANALYZE"
    assert result.rule_id == "NASA_PHA_TRUE"


def test_sentry_object_is_analyzed(asteroid_data):
    asteroid_data["is_potentially_hazardous_asteroid"] = False
    asteroid_data["is_sentry_object"] = True
    from aegis_neo.models import asteroid_from_nasa

    result = screen_asteroid(asteroid_from_nasa(asteroid_data))

    assert result.decision == "ANALYZE"
    assert result.rule_id == "NASA_SENTRY_TRUE"


def test_unflagged_asteroid_is_archived(asteroid_data):
    asteroid_data["is_potentially_hazardous_asteroid"] = False
    asteroid_data["is_sentry_object"] = False
    from aegis_neo.models import asteroid_from_nasa

    result = screen_asteroid(asteroid_from_nasa(asteroid_data))

    assert result.decision == "ARCHIVE"
    assert result.rule_id == "NASA_NO_RISK_FLAGS"


def test_analyze_workflow_creates_assessment_and_passes_checks(asteroid):
    result = process_asteroid(asteroid, 2000, 3500)

    assert result["screening"].decision == "ANALYZE"
    assert result["assessment"] is not None
    assert result["checks"]
    assert all(check.passed for check in result["checks"])


def test_archive_workflow_skips_assessment(asteroid_data):
    asteroid_data["is_potentially_hazardous_asteroid"] = False
    asteroid_data["is_sentry_object"] = False
    from aegis_neo.models import asteroid_from_nasa

    result = process_asteroid(asteroid_from_nasa(asteroid_data), 2000, 3500)

    assert result["screening"].decision == "ARCHIVE"
    assert result["assessment"] is None
    assert result["checks"] == []
