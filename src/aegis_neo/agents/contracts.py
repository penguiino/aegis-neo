
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class AgentRole(str, Enum):
    SPOTTER = "spotter"
    PHYSICIST = "physicist"
    CHECKER = "checker"
    RESEARCHER = "researcher"
    ORCHESTRATOR = "orchestrator"


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


class TaskRequest(BaseModel):
    task_id: str = Field(default_factory=lambda: str(uuid4()))
    investigation_id: str
    assigned_to: AgentRole
    objective: str
    asteroid_id: str | None = None
    input_data: dict[str, Any] = Field(default_factory=dict)
    depends_on_task_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class TaskResult(BaseModel):
    task_id: str
    investigation_id: str
    agent: AgentRole
    status: TaskStatus
    summary: str
    output_data: dict[str, Any] = Field(default_factory=dict)
    evidence: list[str] = Field(default_factory=list)
    error: str | None = None
    completed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
