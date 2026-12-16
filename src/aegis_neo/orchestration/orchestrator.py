from collections.abc import Callable
import sqlite3

from aegis_neo.agents.contracts import (
    AgentRole,
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from aegis_neo.database import save_task_result, update_task_status
from aegis_neo.orchestration.state import InvestigationState


AgentHandler = Callable[[TaskRequest], TaskResult]


class Orchestrator:
    def __init__(
        self,
        state: InvestigationState,
        connection: sqlite3.Connection | None = None,
    ):
        self.state = state
        self.connection = connection
        self.agents: dict[AgentRole, AgentHandler] = {}

    def register_agent(self, role: AgentRole, handler: AgentHandler) -> None:
        if role in self.agents:
            raise ValueError(f"Agent already registered: {role.value}")
        self.agents[role] = handler

    def run_next(self) -> TaskResult:
        task, failed_dependency = self._select_next_task()

        handler = self.agents.get(task.assigned_to)
        if failed_dependency is None and handler is None:
            raise LookupError(
                f"No agent registered for role: {task.assigned_to.value}"
            )

        if self.connection is not None:
            if not update_task_status(self.connection, task.task_id, "running"):
                raise RuntimeError(
                    f"Could not mark task {task.task_id} as running."
                )

        if failed_dependency is not None:
            result = self._create_failure_result(
                task,
                "Task blocked because dependency "
                f"{failed_dependency.task_id} ended with status "
                f"'{failed_dependency.status.value}'.",
            )
        else:
            execution_task = self._task_with_dependency_results(task)
            try:
                result = handler(execution_task)
            except Exception as exc:
                result = self._create_failure_result(
                    task,
                    f"Agent execution failed: {type(exc).__name__}: {exc}",
                )

            validation_error = self._validate_result(task, result)
            if validation_error is not None:
                result = self._create_failure_result(
                    task,
                    f"Invalid agent result: {validation_error}",
                )

        # Persist before mutating in-memory state. save_task_result writes the
        # terminal status and result row in one SQLite transaction.
        if self.connection is not None:
            save_task_result(self.connection, result)

        self.state.complete_task(result)
        return result

    def run_all(self) -> list[TaskResult]:
        results = []
        while self.state.pending_tasks:
            results.append(self.run_next())
        return results

    def _select_next_task(self) -> tuple[TaskRequest, TaskResult | None]:
        for task in self.state.pending_tasks:
            dependency_results = self._get_dependency_results(task)
            failed = next(
                (
                    result for result in dependency_results.values()
                    if result.status != TaskStatus.COMPLETED
                ),
                None,
            )
            if failed is not None:
                return task, failed
            if len(dependency_results) == len(task.depends_on_task_ids):
                return task, None
        raise LookupError(
            "No task is ready to execute. Check for unresolved or cyclic dependencies."
        )

    def _get_dependency_results(self, task: TaskRequest) -> dict[str, TaskResult]:
        completed_by_id = {
            result.task_id: result for result in self.state.completed_tasks
        }
        return {
            task_id: completed_by_id[task_id]
            for task_id in task.depends_on_task_ids
            if task_id in completed_by_id
        }

    def _task_with_dependency_results(self, task: TaskRequest) -> TaskRequest:
        if not task.depends_on_task_ids:
            return task
        dependency_results = self._get_dependency_results(task)
        input_data = {
            **task.input_data,
            "dependency_results": {
                task_id: result.model_dump(mode="json")
                for task_id, result in dependency_results.items()
            },
        }
        return task.model_copy(update={"input_data": input_data})

    @staticmethod
    def _validate_result(task: TaskRequest, result: TaskResult) -> str | None:
        if not isinstance(result, TaskResult):
            return "Agent did not return a TaskResult object."
        if result.task_id != task.task_id:
            return "Task ID does not match the assigned task."
        if result.investigation_id != task.investigation_id:
            return "Investigation ID does not match."
        if result.agent != task.assigned_to:
            return "Result agent does not match the assigned agent."
        if result.status in (TaskStatus.PENDING, TaskStatus.RUNNING):
            return "Agent returned a non-terminal task status."
        return None

    @staticmethod
    def _create_failure_result(task: TaskRequest, error: str) -> TaskResult:
        return TaskResult(
            task_id=task.task_id,
            investigation_id=task.investigation_id,
            agent=task.assigned_to,
            status=TaskStatus.FAILED,
            summary="Task execution failed.",
            error=error,
        )
