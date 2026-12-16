"""Independent checker agent for Physicist assessment results."""

import math
import sqlite3
from typing import Any

from aegis_neo.agents.contracts import AgentRole, TaskRequest, TaskResult, TaskStatus
from aegis_neo.checker import CheckResult, check_assessment, values_match
from aegis_neo.database import get_asteroid_rows, get_investigation
from aegis_neo.database_models import asteroids_from_database_rows


class CheckerAgent:
    """Verify a serialized Physicist assessment against independent calculations and stored observations."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def __call__(self, task: TaskRequest) -> TaskResult:
        if task.assigned_to != AgentRole.CHECKER:
            raise ValueError("CheckerAgent can only execute CHECKER tasks.")
        if not task.asteroid_id:
            raise ValueError("Checker task must include an asteroid ID.")

        investigation = get_investigation(self.connection, task.asteroid_id)
        if investigation is None:
            raise ValueError(f"No investigation exists for asteroid {task.asteroid_id}.")
        if investigation[0] != task.investigation_id:
            raise ValueError("Task investigation ID does not match the registered investigation for this asteroid.")

        rows = get_asteroid_rows(self.connection, task.asteroid_id)
        if not rows:
            raise ValueError(f"No stored asteroid observations found for {task.asteroid_id}.")
        asteroids = asteroids_from_database_rows(rows)
        if len(asteroids) != 1 or asteroids[0].id != task.asteroid_id:
            raise ValueError("Stored asteroid observations could not be reconstructed consistently.")
        asteroid = asteroids[0]
        if not asteroid.close_approach_data:
            raise ValueError(f"Asteroid {asteroid.id} has no close-approach data to verify.")
        approach = min(asteroid.close_approach_data, key=lambda item: item.close_approach_date)

        physicist_data = self._resolve_physicist_output(task)
        assessment = physicist_data.get("assessment")
        if not isinstance(assessment, dict):
            raise ValueError(
                "Checker task must include the serialized assessment from "
                "a completed Physicist task."
            )
        if physicist_data.get("asteroid_id") != task.asteroid_id:
            raise ValueError(
                "Physicist assessment asteroid ID is missing or does not "
                "match the task asteroid ID."
            )
        submitted_approach = physicist_data.get("approach")
        if not isinstance(submitted_approach, dict):
            raise ValueError(
                "Checker task must include the Physicist approach metadata."
            )

        checks = check_assessment(assessment)
        checks.extend(self._check_observations(
            assessment, asteroid, approach, submitted_approach
        ))
        passed = all(check.passed for check in checks)

        return TaskResult(
            task_id=task.task_id,
            investigation_id=task.investigation_id,
            agent=AgentRole.CHECKER,
            status=TaskStatus.COMPLETED,
            summary=("Assessment passed independent verification." if passed
                     else "Assessment failed independent verification."),
            output_data={
                "asteroid_id": asteroid.id,
                "passed": passed,
                "checks": [
                    {"name": check.name, "passed": check.passed, "message": check.message}
                    for check in checks
                ],
            },
            evidence=[check.message for check in checks],
        )


    @staticmethod
    def _resolve_physicist_output(task: TaskRequest) -> dict[str, Any]:
        """Read the Physicist output injected by the Orchestrator.

        Direct input_data remains supported for focused unit tests and
        standalone Checker use. In an orchestrated workflow, the output must
        come from exactly one declared, successfully completed Physicist task.
        """
        dependency_results = task.input_data.get("dependency_results")
        if dependency_results is None:
            return task.input_data

        if not isinstance(dependency_results, dict):
            raise ValueError("Dependency results must be a task-ID mapping.")

        if set(dependency_results) != set(task.depends_on_task_ids):
            raise ValueError(
                "Resolved dependency results do not match the declared task dependencies."
            )

        if len(dependency_results) != 1:
            raise ValueError(
                "Checker requires exactly one Physicist task dependency."
            )

        result = next(iter(dependency_results.values()))
        if not isinstance(result, dict):
            raise ValueError("Physicist dependency result is malformed.")
        if result.get("agent") != AgentRole.PHYSICIST.value:
            raise ValueError("Checker dependency must be a Physicist result.")
        if result.get("status") != TaskStatus.COMPLETED.value:
            raise ValueError("Checker dependency must have completed successfully.")
        if result.get("investigation_id") != task.investigation_id:
            raise ValueError("Physicist dependency belongs to another investigation.")

        output_data = result.get("output_data")
        if not isinstance(output_data, dict):
            raise ValueError("Physicist dependency has no valid output data.")
        return output_data

    @staticmethod
    def _check_observations(
        assessment: dict[str, Any], asteroid: Any, approach: Any,
        submitted_approach: Any = None,
    ) -> list[CheckResult]:
        values = assessment.get("values", {})
        results: list[CheckResult] = []
        diameter = values.get("diameter", {})
        diameter_range = diameter.get("value", {}) if isinstance(diameter, dict) else {}
        expected_diameter = (
            asteroid.estimated_diameter.estimated_diameter_min,
            asteroid.estimated_diameter.estimated_diameter_max,
        )
        actual_diameter = (diameter_range.get("minimum"), diameter_range.get("maximum"))
        diameter_ok = all(
            isinstance(actual, (int, float)) and math.isfinite(actual)
            and values_match(float(actual), float(expected))
            for actual, expected in zip(actual_diameter, expected_diameter)
        )
        results.append(CheckResult(
            "observation:diameter", diameter_ok,
            "Diameter matches the persisted NASA observation." if diameter_ok
            else f"Diameter does not match the persisted NASA observation {expected_diameter} m; got {actual_diameter}.",
        ))

        velocity_record = values.get("relative_velocity", {})
        actual_velocity = velocity_record.get("value") if isinstance(velocity_record, dict) else None
        expected_velocity = approach.relative_velocity.kilometers_per_second
        velocity_ok = (
            isinstance(actual_velocity, (int, float)) and math.isfinite(actual_velocity)
            and values_match(float(actual_velocity), float(expected_velocity))
        )
        results.append(CheckResult(
            "observation:relative_velocity", velocity_ok,
            "Relative velocity matches the selected persisted close approach." if velocity_ok
            else f"Relative velocity does not match the selected persisted close approach {expected_velocity} km/s; got {actual_velocity}.",
        ))

        if submitted_approach is not None:
            selected_date = (submitted_approach.get("close_approach_date")
                             if isinstance(submitted_approach, dict) else None)
            date_ok = selected_date == approach.close_approach_date
            results.append(CheckResult(
                "observation:approach_date", date_ok,
                "Selected close-approach date matches the persisted record." if date_ok
                else f"Selected close-approach date mismatch: expected {approach.close_approach_date}, got {selected_date}.",
            ))
        return results
