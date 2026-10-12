from dataclasses import dataclass
from typing import Literal

from aegis_neo.models import Asteroid

ScreeningDecision = Literal["ARCHIVE", "ANALYZE"]


@dataclass
class ScreeningResult:
    decision: ScreeningDecision
    rule_id: str
    reasons: list[str]


def screen_asteroid(asteroid: Asteroid) -> ScreeningResult:
    if asteroid.is_potentially_hazardous_asteroid:
        return ScreeningResult(
            decision="ANALYZE",
            rule_id="NASA_PHA_TRUE",
            reasons=[
                "NASA classifies the asteroid as potentially hazardous."
            ],
        )

    if asteroid.is_sentry_object:
        return ScreeningResult(
            decision="ANALYZE",
            rule_id="NASA_SENTRY_TRUE",
            reasons=[
                "NASA identifies the asteroid as a Sentry object."
            ],
        )

    return ScreeningResult(
        decision="ARCHIVE",
        rule_id="NASA_NO_RISK_FLAGS",
        reasons=[
            "NASA does not classify the asteroid as potentially hazardous "
            "and does not identify it as a Sentry object."
        ],
    )
