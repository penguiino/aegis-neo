from dataclasses import asdict
import math
import sqlite3

from aegis_neo.agents.contracts import (
    AgentRole,
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from aegis_neo.assessment_builder import build_assessment
from aegis_neo.database import get_asteroid_rows, get_investigation
from aegis_neo.database_models import asteroids_from_database_rows


class PhysicistAgent:
    """Build a traceable physical assessment for a registered investigation."""

    def __init__(
        self,
        connection: sqlite3.Connection,
        density_min_kg_m3: float,
        density_max_kg_m3: float,
    ) -> None:
        if not math.isfinite(density_min_kg_m3) or density_min_kg_m3 <= 0:
            raise ValueError("Minimum density must be a finite positive number.")

        if not math.isfinite(density_max_kg_m3) or density_max_kg_m3 <= 0:
            raise ValueError("Maximum density must be a finite positive number.")

        if density_min_kg_m3 > density_max_kg_m3:
            raise ValueError("Minimum density cannot exceed maximum density.")

        self.connection = connection
        self.density_min_kg_m3 = density_min_kg_m3
        self.density_max_kg_m3 = density_max_kg_m3

    def __call__(self, task: TaskRequest) -> TaskResult:
        if task.assigned_to != AgentRole.PHYSICIST:
            raise ValueError("PhysicistAgent can only execute PHYSICIST tasks.")

        if not task.asteroid_id:
            raise ValueError("Physicist task must include an asteroid ID.")

        investigation = get_investigation(
            self.connection,
            task.asteroid_id,
        )
        if investigation is None:
            raise ValueError(
                f"No investigation exists for asteroid {task.asteroid_id}."
            )

        registered_investigation_id = investigation[0]
        if registered_investigation_id != task.investigation_id:
            raise ValueError(
                "Task investigation ID does not match the registered "
                "investigation for this asteroid."
            )

        rows = get_asteroid_rows(self.connection, task.asteroid_id)
        if not rows:
            raise ValueError(
                f"No stored asteroid observations found for {task.asteroid_id}."
            )

        asteroids = asteroids_from_database_rows(rows)
        if len(asteroids) != 1 or asteroids[0].id != task.asteroid_id:
            raise ValueError(
                "Stored asteroid observations could not be reconstructed "
                "consistently."
            )

        asteroid = asteroids[0]
        if not asteroid.close_approach_data:
            raise ValueError(
                f"Asteroid {asteroid.id} has no close-approach data to assess."
            )

        # Preserve the selection policy already used by workflow.py.
        approach = min(
            asteroid.close_approach_data,
            key=lambda item: item.close_approach_date,
        )

        assessment = build_assessment(
            asteroid=asteroid,
            approach=approach,
            density_min_kg_m3=self.density_min_kg_m3,
            density_max_kg_m3=self.density_max_kg_m3,
        )

        evidence = [
            (
                f"{value.name}: {value.value} {value.unit}; "
                f"type={value.value_type}; source={value.source}"
            )
            for value in assessment.values.values()
        ]
        evidence.append(
            "Selected close approach: "
            f"{approach.close_approach_date_full}; "
            f"orbiting body={approach.orbiting_body}."
        )

        return TaskResult(
            task_id=task.task_id,
            investigation_id=task.investigation_id,
            agent=AgentRole.PHYSICIST,
            status=TaskStatus.COMPLETED,
            summary=(
                f"Physical screening assessment constructed for "
                f"{asteroid.name}."
            ),
            output_data={
                "asteroid_id": asteroid.id,
                "asteroid_name": asteroid.name,
                "approach": {
                    "close_approach_date": approach.close_approach_date,
                    "close_approach_date_full": (
                        approach.close_approach_date_full
                    ),
                    "epoch_date_close_approach": (
                        approach.epoch_date_close_approach
                    ),
                    "miss_distance": approach.miss_distance.model_dump(mode="json"),
                    "relative_velocity": approach.relative_velocity.model_dump(mode="json"),
                    "orbiting_body": approach.orbiting_body,
                },
                "assessment": asdict(assessment),
            },
            evidence=evidence,
        )
