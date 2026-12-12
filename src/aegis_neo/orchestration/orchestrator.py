
from collections.abc import Callable

from aegis_neo.agents.contracts import (
    AgentRole,
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from aegis_neo.orchestration.state import InvestigationState


# An agent handler is a function that accepts a task
# and returns a result.
AgentHandler = Callable[[TaskRequest], TaskResult]


class Orchestrator:
    def __init__(self, state: InvestigationState):
        self.state = state
        self.agents: dict[AgentRole, AgentHandler] = {}

    def register_agent(
        self,
        role: AgentRole,
        handler: AgentHandler,
    ) -> None:
        if role in self.agents:
            raise ValueError(f"Agent already registered: {role.value}")

        self.agents[role] = handler

    def run_next(self) -> TaskResult:
        if not self.state.pending_tasks:
            raise LookupError("No pending tasks to execute.")

        task = self.state.pending_tasks[0]

        handler = self.agents.get(task.assigned_to)

        if handler is None:
            raise LookupError(
                f"No agent registered for role: {task.assigned_to.value}"
            )

        try:
            result = handler(task)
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

        self.state.complete_task(result)

        return result

    def run_all(self) -> list[TaskResult]:
        results = []

        while self.state.pending_tasks:
            result = self.run_next()
            results.append(result)

        return results

    @staticmethod
    def _validate_result(
        task: TaskRequest,
        result: TaskResult,
    ) -> str | None:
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
    def _create_failure_result(
        task: TaskRequest,
        error: str,
    ) -> TaskResult:
        return TaskResult(
            task_id=task.task_id,
            investigation_id=task.investigation_id,
            agent=task.assigned_to,
            status=TaskStatus.FAILED,
            summary="Task execution failed.",
            error=error,
        )
