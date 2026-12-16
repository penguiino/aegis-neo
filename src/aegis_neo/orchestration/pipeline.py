"""Coordinate and resume the deterministic Physicist -> Checker pipeline."""

from dataclasses import dataclass
from datetime import datetime
import sqlite3

from aegis_neo.agents.checker import CheckerAgent
from aegis_neo.agents.contracts import AgentRole, TaskRequest, TaskResult, TaskStatus
from aegis_neo.agents.physicist import PhysicistAgent
from aegis_neo.database import (
    create_tasks,
    get_investigation,
    get_task_dependencies,
    get_task_result,
    get_tasks_for_investigation,
    reset_interrupted_tasks,
    update_investigation_status,
)
from aegis_neo.orchestration.orchestrator import Orchestrator
from aegis_neo.orchestration.state import InvestigationState


@dataclass(frozen=True)
class InvestigationRunSummary:
    investigation_id: str
    asteroid_id: str
    status: str
    verification_passed: bool
    results: list[TaskResult]


class InvestigationPipeline:
    """Run and persist the Physicist -> Checker lifecycle for one investigation."""

    def __init__(
        self,
        connection: sqlite3.Connection,
        density_min_kg_m3: float,
        density_max_kg_m3: float,
    ) -> None:
        self.connection = connection
        self.physicist = PhysicistAgent(
            connection, density_min_kg_m3, density_max_kg_m3
        )
        self.checker = CheckerAgent(connection)

    def run(self, asteroid_id: str) -> InvestigationRunSummary:
        investigation = get_investigation(self.connection, asteroid_id)
        if investigation is None:
            raise ValueError(
                f"No registered investigation exists for asteroid {asteroid_id}."
            )

        investigation_id, _, asteroid_name, persisted_status = investigation[:4]
        task_rows = get_tasks_for_investigation(self.connection, investigation_id)

        # Terminal investigations are immutable: return their history only
        # after checking that the persisted task graph supports the final status.
        if persisted_status in {"completed", "failed"}:
            if not task_rows:
                raise RuntimeError(
                    f"Investigation {investigation_id} is marked {persisted_status} "
                    "but has no persisted tasks."
                )
            state = self._restore_state(
                investigation_id, asteroid_id, asteroid_name, task_rows
            )
            self._validate_terminal_investigation(
                investigation_id, persisted_status, state
            )
            self._validate_pipeline_task_graph(task_rows)
            return self._summary_from_state(
                investigation_id, asteroid_id, persisted_status, state
            )

        if not task_rows:
            state = InvestigationState(
                investigation_id=investigation_id,
                asteroid_id=asteroid_id,
                asteroid_name=asteroid_name,
            )
            physics_task = TaskRequest(
                investigation_id=investigation_id,
                assigned_to=AgentRole.PHYSICIST,
                objective="Build a traceable physical screening assessment.",
                asteroid_id=asteroid_id,
            )
            state.add_task(physics_task)

            checker_task = TaskRequest(
                investigation_id=investigation_id,
                assigned_to=AgentRole.CHECKER,
                objective="Independently verify the Physicist assessment.",
                asteroid_id=asteroid_id,
                depends_on_task_ids=[physics_task.task_id],
            )
            state.add_task(checker_task)
            # Persist the complete initial dependency graph atomically. A
            # process interruption cannot leave only half of the pipeline.
            create_tasks(self.connection, [physics_task, checker_task])
            task_rows = get_tasks_for_investigation(
                self.connection, investigation_id
            )
        else:
            # A RUNNING status means the previous process stopped before it
            # could persist a terminal result. The current agents are safe to
            # retry because they only read stored observations and calculate.
            reset_interrupted_tasks(self.connection, investigation_id)
            task_rows = get_tasks_for_investigation(
                self.connection, investigation_id
            )
            unsupported_running = [
                row for row in task_rows if row["status"] == "running"
            ]
            if unsupported_running:
                roles = sorted({row["assigned_to"] for row in unsupported_running})
                raise RuntimeError(
                    "Cannot automatically retry interrupted tasks for agent "
                    f"roles without a recovery policy: {roles}."
                )
            state = self._restore_state(
                investigation_id, asteroid_id, asteroid_name, task_rows
            )

        if not task_rows:
            raise RuntimeError("Investigation has no persisted agent tasks.")

        self._validate_pipeline_task_graph(task_rows)

        orchestrator = Orchestrator(state, connection=self.connection)
        orchestrator.register_agent(AgentRole.PHYSICIST, self.physicist)
        orchestrator.register_agent(AgentRole.CHECKER, self.checker)

        if state.pending_tasks:
            if not update_investigation_status(
                self.connection, investigation_id, "in_progress"
            ):
                raise RuntimeError(
                    f"Could not mark investigation {investigation_id} as in progress."
                )
            orchestrator.run_all()

        checker_result = next(
            (
                result for result in state.completed_tasks
                if result.agent == AgentRole.CHECKER
            ),
            None,
        )
        if checker_result is None:
            raise RuntimeError("Checker task did not produce a terminal result.")

        verification_passed = (
            checker_result.status == TaskStatus.COMPLETED
            and checker_result.output_data.get("passed") is True
        )
        final_status = "completed" if verification_passed else "failed"

        if not update_investigation_status(
            self.connection, investigation_id, final_status
        ):
            raise RuntimeError(
                f"Could not persist final status for investigation {investigation_id}."
            )

        return self._summary_from_state(
            investigation_id, asteroid_id, final_status, state
        )

    def _restore_state(
        self,
        investigation_id: str,
        asteroid_id: str,
        asteroid_name: str | None,
        task_rows: list[dict],
    ) -> InvestigationState:
        """Rebuild Pydantic contracts and in-memory task state from SQLite."""
        state = InvestigationState(
            investigation_id=investigation_id,
            asteroid_id=asteroid_id,
            asteroid_name=asteroid_name,
        )

        # Register every task first. This allows a task to refer to an earlier
        # task even when that dependency's result is already terminal.
        for row in task_rows:
            dependencies = get_task_dependencies(self.connection, row["task_id"])
            task = TaskRequest(
                task_id=row["task_id"],
                investigation_id=row["investigation_id"],
                assigned_to=row["assigned_to"],
                objective=row["objective"],
                asteroid_id=row["asteroid_id"],
                input_data=row["input_data"],
                depends_on_task_ids=dependencies,
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            state.add_task(task)

        # Terminal database statuses and their result payloads are converted
        # back into TaskResult models. Their status/agent come from agent_tasks;
        # the remaining fields come from agent_task_results.
        for row in task_rows:
            stored = get_task_result(self.connection, row["task_id"])
            is_terminal = row["status"] in {"completed", "failed", "rejected"}
            if is_terminal and stored is None:
                raise RuntimeError(
                    f"Terminal task {row['task_id']} has no persisted result."
                )
            if not is_terminal and stored is not None:
                raise RuntimeError(
                    f"Non-terminal task {row['task_id']} unexpectedly has a result."
                )
            if is_terminal:
                if row["completed_at"] is None:
                    raise RuntimeError(
                        f"Terminal task {row['task_id']} has no completion timestamp."
                    )
                result = TaskResult(
                    task_id=stored["task_id"],
                    investigation_id=stored["investigation_id"],
                    agent=row["assigned_to"],
                    status=row["status"],
                    summary=stored["summary"],
                    output_data=stored["output_data"],
                    evidence=stored["evidence"],
                    error=stored["error"],
                    completed_at=datetime.fromisoformat(row["completed_at"]),
                )
                state.complete_task(result)
        return state

    def _validate_pipeline_task_graph(self, task_rows: list[dict]) -> None:
        """Validate the exact Physicist -> Checker graph this pipeline owns."""
        physicist_tasks = [
            row for row in task_rows if row["assigned_to"] == AgentRole.PHYSICIST.value
        ]
        checker_tasks = [
            row for row in task_rows if row["assigned_to"] == AgentRole.CHECKER.value
        ]
        if len(task_rows) != 2 or len(physicist_tasks) != 1 or len(checker_tasks) != 1:
            roles = [row["assigned_to"] for row in task_rows]
            raise RuntimeError(
                "The investigation task history does not match the required "
                f"Physicist -> Checker pipeline. Persisted roles: {roles}."
            )

        physics_task = physicist_tasks[0]
        checker_task = checker_tasks[0]
        physics_dependencies = get_task_dependencies(
            self.connection, physics_task["task_id"]
        )
        checker_dependencies = get_task_dependencies(
            self.connection, checker_task["task_id"]
        )
        if physics_dependencies or checker_dependencies != [physics_task["task_id"]]:
            raise RuntimeError(
                "The persisted task dependencies do not match the required "
                "Physicist -> Checker relationship."
            )

    @staticmethod
    def _validate_terminal_investigation(
        investigation_id: str,
        persisted_status: str,
        state: InvestigationState,
    ) -> None:
        """Ensure a terminal investigation agrees with its persisted tasks."""
        if state.pending_tasks:
            task_ids = [task.task_id for task in state.pending_tasks]
            raise RuntimeError(
                f"Investigation {investigation_id} is marked {persisted_status} "
                f"but still has non-terminal tasks: {task_ids}."
            )

        checker_results = [
            result for result in state.completed_tasks
            if result.agent == AgentRole.CHECKER
        ]
        if len(checker_results) != 1:
            raise RuntimeError(
                f"Investigation {investigation_id} must have exactly one "
                "persisted Checker result to be terminal."
            )

        checker_result = checker_results[0]
        verification_passed = (
            checker_result.status == TaskStatus.COMPLETED
            and checker_result.output_data.get("passed") is True
        )
        all_tasks_succeeded = all(
            result.status == TaskStatus.COMPLETED
            for result in state.completed_tasks
        )

        if persisted_status == "completed":
            if not verification_passed or not all_tasks_succeeded:
                raise RuntimeError(
                    f"Investigation {investigation_id} is marked completed, "
                    "but its persisted task results do not show successful verification."
                )
        elif verification_passed and all_tasks_succeeded:
            raise RuntimeError(
                f"Investigation {investigation_id} is marked failed, "
                "but all persisted tasks show successful verification."
            )

    @staticmethod
    def _summary_from_state(
        investigation_id: str,
        asteroid_id: str,
        status: str,
        state: InvestigationState,
    ) -> InvestigationRunSummary:
        results = list(state.completed_tasks)
        checker_result = next(
            (result for result in results if result.agent == AgentRole.CHECKER),
            None,
        )
        passed = (
            checker_result is not None
            and checker_result.status == TaskStatus.COMPLETED
            and checker_result.output_data.get("passed") is True
        )
        return InvestigationRunSummary(
            investigation_id=investigation_id,
            asteroid_id=asteroid_id,
            status=status,
            verification_passed=passed,
            results=results,
        )
