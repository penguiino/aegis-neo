
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, Field

from aegis_neo.agents.contracts import (
    TaskRequest,
    TaskResult,
)


class InvestigationState(BaseModel):
    investigation_id: str = Field(
        default_factory=lambda: str(uuid4())
    )

    asteroid_id: str
    asteroid_name: str | None = None

    status: str = "initialized"

    candidate_data: dict = Field(default_factory=dict)
    physics_results: dict = Field(default_factory=dict)
    validation_results: dict = Field(default_factory=dict)
    research_findings: list[dict] = Field(default_factory=list)

    pending_tasks: list[TaskRequest] = Field(default_factory=list)
    completed_tasks: list[TaskResult] = Field(default_factory=list)

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    def add_task(self, task: TaskRequest) -> None:
        if task.investigation_id != self.investigation_id:
            raise ValueError("Task belongs to another investigation.")

        self.pending_tasks.append(task)
        self.updated_at = datetime.now(timezone.utc)

    def complete_task(self, result: TaskResult) -> None:
        if result.investigation_id != self.investigation_id:
            raise ValueError("Result belongs to another investigation.")

        task = next(
            (
                item
                for item in self.pending_tasks
                if item.task_id == result.task_id
            ),
            None,
        )

        if task is None:
            raise ValueError("Task does not exist in pending tasks.")

        self.pending_tasks.remove(task)
        self.completed_tasks.append(result)
        self.updated_at = datetime.now(timezone.utc)
