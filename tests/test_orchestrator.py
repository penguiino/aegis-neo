
import pytest

from aegis_neo.agents.contracts import (
    AgentRole,
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from aegis_neo.orchestration.orchestrator import Orchestrator
from aegis_neo.orchestration.state import InvestigationState


def make_task(state, role=AgentRole.PHYSICIST):
    task = TaskRequest(
        investigation_id=state.investigation_id,
        assigned_to=role,
        objective="Analyze asteroid",
    )
    state.add_task(task)
    return task


def successful_handler(task):
    return TaskResult(
        task_id=task.task_id,
        investigation_id=task.investigation_id,
        agent=task.assigned_to,
        status=TaskStatus.COMPLETED,
        summary="Analysis completed.",
    )


def test_orchestrator_executes_registered_agent():
    state = InvestigationState(asteroid_id="3014117")
    task = make_task(state)

    orchestrator = Orchestrator(state)
    orchestrator.register_agent(
        AgentRole.PHYSICIST,
        successful_handler,
    )

    result = orchestrator.run_next()

    assert result.status == TaskStatus.COMPLETED
    assert result.task_id == task.task_id
    assert len(state.pending_tasks) == 0
    assert len(state.completed_tasks) == 1


def test_orchestrator_rejects_duplicate_registration():
    state = InvestigationState(asteroid_id="3014117")
    orchestrator = Orchestrator(state)

    orchestrator.register_agent(
        AgentRole.PHYSICIST,
        successful_handler,
    )

    with pytest.raises(ValueError):
        orchestrator.register_agent(
            AgentRole.PHYSICIST,
            successful_handler,
        )


def test_orchestrator_rejects_unregistered_agent():
    state = InvestigationState(asteroid_id="3014117")
    make_task(state)

    orchestrator = Orchestrator(state)

    with pytest.raises(LookupError):
        orchestrator.run_next()

    assert len(state.pending_tasks) == 1


def test_orchestrator_records_agent_exception():
    state = InvestigationState(asteroid_id="3014117")
    make_task(state)

    def failing_handler(task):
        raise RuntimeError("Simulation failed")

    orchestrator = Orchestrator(state)
    orchestrator.register_agent(
        AgentRole.PHYSICIST,
        failing_handler,
    )

    result = orchestrator.run_next()

    assert result.status == TaskStatus.FAILED
    assert "Simulation failed" in result.error
    assert len(state.pending_tasks) == 0
    assert len(state.completed_tasks) == 1


def test_orchestrator_rejects_result_from_wrong_agent():
    state = InvestigationState(asteroid_id="3014117")
    make_task(state, AgentRole.PHYSICIST)

    def incorrect_handler(task):
        return TaskResult(
            task_id=task.task_id,
            investigation_id=task.investigation_id,
            agent=AgentRole.SPOTTER,
            status=TaskStatus.COMPLETED,
            summary="Incorrect agent.",
        )

    orchestrator = Orchestrator(state)
    orchestrator.register_agent(
        AgentRole.PHYSICIST,
        incorrect_handler,
    )

    result = orchestrator.run_next()

    assert result.status == TaskStatus.FAILED
    assert "assigned agent" in result.error


def test_orchestrator_runs_all_pending_tasks():
    state = InvestigationState(asteroid_id="3014117")

    first = make_task(state)
    second = make_task(state)

    orchestrator = Orchestrator(state)
    orchestrator.register_agent(
        AgentRole.PHYSICIST,
        successful_handler,
    )

    results = orchestrator.run_all()

    assert len(results) == 2
    assert results[0].task_id == first.task_id
    assert results[1].task_id == second.task_id
    assert len(state.pending_tasks) == 0
    assert len(state.completed_tasks) == 2


def test_orchestrator_rejects_non_terminal_result():
    state = InvestigationState(asteroid_id="3014117")
    make_task(state)

    def unfinished_handler(task):
        return TaskResult(
            task_id=task.task_id,
            investigation_id=task.investigation_id,
            agent=task.assigned_to,
            status=TaskStatus.RUNNING,
            summary="Still running.",
        )

    orchestrator = Orchestrator(state)
    orchestrator.register_agent(
        AgentRole.PHYSICIST,
        unfinished_handler,
    )

    result = orchestrator.run_next()

    assert result.status == TaskStatus.FAILED
    assert "non-terminal" in result.error
