from aegis_neo.agents.contracts import (
    AgentRole,
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from aegis_neo.models import Asteroid
from aegis_neo.screening import ScreeningResult, screen_asteroid


class SpotterAgent:
    """Screens asteroids directly or executes a validated agent task."""

    def screen(self, asteroid: Asteroid) -> ScreeningResult:
        """Apply the deterministic screening rules to one asteroid."""
        return screen_asteroid(asteroid)

    def __call__(self, task: TaskRequest) -> TaskResult:
        if task.assigned_to != AgentRole.SPOTTER:
            raise ValueError(
                "SpotterAgent can only execute SPOTTER tasks."
            )

        if not task.asteroid_id:
            raise ValueError(
                "Spotter task must include an asteroid ID."
            )

        asteroid_data = task.input_data.get("asteroid")

        if not isinstance(asteroid_data, dict):
            raise ValueError(
                "Spotter task must include asteroid data "
                "under input_data['asteroid']."
            )

        asteroid = Asteroid.model_validate(asteroid_data)

        if asteroid.id != task.asteroid_id:
            raise ValueError(
                "Asteroid ID in task does not match asteroid data."
            )

        screening = self.screen(asteroid)

        evidence = [
            (
                "NASA NEO feed: "
                "is_potentially_hazardous_asteroid="
                f"{asteroid.is_potentially_hazardous_asteroid}"
            ),
            (
                "NASA NEO feed: "
                f"is_sentry_object={asteroid.is_sentry_object}"
            ),
        ]

        return TaskResult(
            task_id=task.task_id,
            investigation_id=task.investigation_id,
            agent=AgentRole.SPOTTER,
            status=TaskStatus.COMPLETED,
            summary=(
                f"{asteroid.name} screened: "
                f"{screening.decision}."
            ),
            output_data={
                "asteroid_id": asteroid.id,
                "asteroid_name": asteroid.name,
                "decision": screening.decision,
                "rule_id": screening.rule_id,
                "reasons": screening.reasons,
                "screening_flags": {
                    "potentially_hazardous": (
                        asteroid.is_potentially_hazardous_asteroid
                    ),
                    "sentry_object": asteroid.is_sentry_object,
                },
            },
            evidence=evidence,
        )
