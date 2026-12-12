
import pytest

from aegis_neo.agents.contracts import (
    AgentRole,
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from aegis_neo.orchestration.state import InvestigationState


def test_task_request_generates_unique_ids():
    first = TaskRequest(
        investigation_id="investigation-1",
        assigned_to=AgentRole.PHYSICIST,
        objective="Analyze asteroid",
    )

    second = TaskRequest(
        investigation_id="investigation-1",
        assigned_to=AgentRole.PHYSICIST,
        objective="Analyze asteroid",
    )

    assert first.task_id != second.task_id


def test_investigation_accepts_and_completes_task():
    state = InvestigationState(asteroid_id="3014117")

    task = TaskRequest(
        investigation_id=state.investigation_id,
        assigned_to=AgentRole.PHYSICIST,
        objective="Calculate physical properties",
    )

    state.add_task(task)

    result = TaskResult(
        task_id=task.task_id,
        investigation_id=state.investigation_id,
        agent=AgentRole.PHYSICIST,
        status=TaskStatus.COMPLETED,
        summary="Analysis completed",
    )

    state.complete_task(result)

    assert len(state.pending_tasks) == 0
    assert len(state.completed_tasks) == 1


def test_state_rejects_task_from_another_investigation():
    state = InvestigationState(asteroid_id="3014117")

    task = TaskRequest(
        investigation_id="different-investigation",
        assigned_to=AgentRole.PHYSICIST,
        objective="Analyze asteroid",
    )

    with pytest.raises(ValueError):
        state.add_task(task)


def test_state_rejects_unknown_task_result():
    state = InvestigationState(asteroid_id="3014117")

    result = TaskResult(
        task_id="unknown-task",
        investigation_id=state.investigation_id,
        agent=AgentRole.PHYSICIST,
        status=TaskStatus.COMPLETED,
        summary="Analysis completed",
    )

    with pytest.raises(ValueError):
        state.complete_task(result)
