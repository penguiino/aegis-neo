from typing import Any

from aegis_neo.assessment import Assessment
from aegis_neo.assessment_builder import build_assessment
from aegis_neo.checker import CheckResult, check_assessment
from aegis_neo.models import Asteroid
from aegis_neo.screening import ScreeningResult, screen_asteroid


def process_asteroid(
    asteroid: Asteroid,
    density_min_kg_m3: float,
    density_max_kg_m3: float,
) -> dict[str, Any]:
    """Screen one asteroid and assess it when the screening rules require it."""
    screening: ScreeningResult = screen_asteroid(asteroid)

    if screening.decision == "ARCHIVE":
        return {
            "screening": screening,
            "assessment": None,
            "checks": [],
        }

    if not asteroid.close_approach_data:
        raise ValueError(
            f"Asteroid {asteroid.id} has no close-approach data to assess."
        )

    # Close approaches are ordered by date when reconstructed from SQLite.
    # The first entry is the earliest stored approach.
    approach = min(
        asteroid.close_approach_data,
        key=lambda item: item.close_approach_date,
    )

    assessment: Assessment = build_assessment(
        asteroid=asteroid,
        approach=approach,
        density_min_kg_m3=density_min_kg_m3,
        density_max_kg_m3=density_max_kg_m3,
    )
    checks: list[CheckResult] = check_assessment(assessment)

    return {
        "screening": screening,
        "assessment": assessment,
        "checks": checks,
    }
