import copy
import sqlite3

import pytest

from aegis_neo.database import (
    create_database,
    create_investigation,
    get_investigation,
    save_asteroid,
    get_tasks_for_investigation,
    get_task_dependencies,
    get_task_result,
)
from aegis_neo.models import asteroid_from_nasa
from aegis_neo.orchestration.pipeline import InvestigationPipeline
from aegis_neo.agents.contracts import AgentRole, TaskStatus


def make_connection():
    connection = sqlite3.connect(":memory:")
    create_database(connection)
    return connection


def register_investigation(connection, asteroid_id="3014117"):
    assert create_investigation(
        connection,
        "investigation-pipeline-002",
        asteroid_id,
        "(1998 SL36)",
        "ANALYZE",
        "NASA_PHA_TRUE",
    )


def test_pipeline_completes_after_successful_independent_check(asteroid_data):
    connection = make_connection()
    asteroid = asteroid_from_nasa(copy.deepcopy(asteroid_data))
    save_asteroid(connection, asteroid)
    register_investigation(connection, asteroid.id)

    summary = InvestigationPipeline(connection, 2000, 3500).run(asteroid.id)

    investigation = get_investigation(connection, asteroid.id)
    assert [result.agent for result in summary.results] == [
        AgentRole.PHYSICIST,
        AgentRole.CHECKER,
    ]
    assert all(result.status == TaskStatus.COMPLETED for result in summary.results)
    assert summary.verification_passed is True
    assert summary.status == "completed"
    assert investigation[3] == "completed"

    persisted_tasks = get_tasks_for_investigation(
        connection, summary.investigation_id
    )
    assert len(persisted_tasks) == 2
    assert [task["status"] for task in persisted_tasks] == [
        "completed", "completed"
    ]
    assert get_task_dependencies(
        connection, persisted_tasks[1]["task_id"]
    ) == [persisted_tasks[0]["task_id"]]
    assert all(
        get_task_result(connection, task["task_id"]) is not None
        for task in persisted_tasks
    )
    connection.close()


def test_pipeline_marks_investigation_failed_when_physics_fails():
    connection = make_connection()
    register_investigation(connection)

    summary = InvestigationPipeline(connection, 2000, 3500).run("3014117")

    investigation = get_investigation(connection, "3014117")
    assert summary.results[0].status == TaskStatus.FAILED
    assert summary.results[1].status == TaskStatus.FAILED
    assert "blocked because dependency" in summary.results[1].error
    assert summary.verification_passed is False
    assert summary.status == "failed"
    assert investigation[3] == "failed"
    connection.close()


def test_pipeline_rejects_unknown_investigation():
    connection = make_connection()

    with pytest.raises(ValueError, match="No registered investigation"):
        InvestigationPipeline(connection, 2000, 3500).run("unknown-asteroid")

    connection.close()


def test_pipeline_resumes_checker_without_reexecuting_completed_physicist(asteroid_data):
    from aegis_neo.agents.contracts import TaskRequest
    from aegis_neo.agents.physicist import PhysicistAgent
    from aegis_neo.database import create_task, save_task_result, update_task_status

    connection = make_connection()
    asteroid = asteroid_from_nasa(copy.deepcopy(asteroid_data))
    save_asteroid(connection, asteroid)
    register_investigation(connection, asteroid.id)
    investigation_id = get_investigation(connection, asteroid.id)[0]

    physics_task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.PHYSICIST,
        objective="Build a traceable physical screening assessment.",
        asteroid_id=asteroid.id,
    )
    create_task(connection, physics_task)
    checker_task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.CHECKER,
        objective="Independently verify the Physicist assessment.",
        asteroid_id=asteroid.id,
        depends_on_task_ids=[physics_task.task_id],
    )
    create_task(connection, checker_task)

    assert update_task_status(connection, physics_task.task_id, "running")
    physics_result = PhysicistAgent(connection, 2000, 3500)(physics_task)
    save_task_result(connection, physics_result)

    pipeline = InvestigationPipeline(connection, 2000, 3500)

    def physicist_must_not_run(_task):
        raise AssertionError("Completed Physicist task was executed again.")

    pipeline.physicist = physicist_must_not_run
    summary = pipeline.run(asteroid.id)

    assert summary.status == "completed"
    assert summary.verification_passed is True
    assert [result.task_id for result in summary.results] == [
        physics_task.task_id, checker_task.task_id
    ]
    assert summary.results[0] == physics_result
    assert get_tasks_for_investigation(connection, investigation_id)[0]["status"] == "completed"
    assert get_tasks_for_investigation(connection, investigation_id)[1]["status"] == "completed"
    assert len(get_tasks_for_investigation(connection, investigation_id)) == 2
    connection.close()


def test_pipeline_recovers_interrupted_running_task(asteroid_data):
    from aegis_neo.agents.contracts import TaskRequest
    from aegis_neo.database import create_task, update_task_status

    connection = make_connection()
    asteroid = asteroid_from_nasa(copy.deepcopy(asteroid_data))
    save_asteroid(connection, asteroid)
    register_investigation(connection, asteroid.id)
    investigation_id = get_investigation(connection, asteroid.id)[0]

    physics_task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.PHYSICIST,
        objective="Build a traceable physical screening assessment.",
        asteroid_id=asteroid.id,
    )
    create_task(connection, physics_task)
    checker_task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.CHECKER,
        objective="Independently verify the Physicist assessment.",
        asteroid_id=asteroid.id,
        depends_on_task_ids=[physics_task.task_id],
    )
    create_task(connection, checker_task)
    assert update_task_status(connection, physics_task.task_id, "running")

    summary = InvestigationPipeline(connection, 2000, 3500).run(asteroid.id)

    assert summary.status == "completed"
    assert [result.task_id for result in summary.results] == [
        physics_task.task_id, checker_task.task_id
    ]
    tasks = get_tasks_for_investigation(connection, investigation_id)
    assert [task["status"] for task in tasks] == ["completed", "completed"]
    assert tasks[0]["started_at"] is not None
    connection.close()


def test_repeated_completed_pipeline_run_returns_history_without_new_tasks(
    asteroid_data, monkeypatch
):
    connection = make_connection()
    asteroid = asteroid_from_nasa(copy.deepcopy(asteroid_data))
    save_asteroid(connection, asteroid)
    register_investigation(connection, asteroid.id)

    first_pipeline = InvestigationPipeline(connection, 2000, 3500)
    first = first_pipeline.run(asteroid.id)
    original_tasks = get_tasks_for_investigation(connection, first.investigation_id)

    second_pipeline = InvestigationPipeline(connection, 2000, 3500)

    def must_not_run(_task):
        raise AssertionError("Completed agent was executed again.")

    second_pipeline.physicist = must_not_run
    second_pipeline.checker = must_not_run
    second = second_pipeline.run(asteroid.id)

    assert second.status == "completed"
    assert second.verification_passed is True
    assert [result.task_id for result in second.results] == [
        result.task_id for result in first.results
    ]
    assert get_tasks_for_investigation(connection, first.investigation_id) == original_tasks
    connection.close()


def test_completed_investigation_without_tasks_is_rejected():
    connection = make_connection()
    register_investigation(connection)
    investigation_id = get_investigation(connection, "3014117")[0]
    from aegis_neo.database import update_investigation_status

    assert update_investigation_status(connection, investigation_id, "completed")
    with pytest.raises(RuntimeError, match="has no persisted tasks"):
        InvestigationPipeline(connection, 2000, 3500).run("3014117")
    connection.close()


def test_completed_investigation_with_pending_tasks_is_rejected():
    from aegis_neo.agents.contracts import TaskRequest
    from aegis_neo.database import create_task, update_investigation_status

    connection = make_connection()
    register_investigation(connection)
    investigation_id = get_investigation(connection, "3014117")[0]
    task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.PHYSICIST,
        objective="Build assessment",
        asteroid_id="3014117",
    )
    create_task(connection, task)
    assert update_investigation_status(connection, investigation_id, "completed")

    with pytest.raises(RuntimeError, match="non-terminal tasks"):
        InvestigationPipeline(connection, 2000, 3500).run("3014117")
    connection.close()


def test_failed_investigation_returns_persisted_failure_without_rerunning():
    connection = make_connection()
    register_investigation(connection)
    pipeline = InvestigationPipeline(connection, 2000, 3500)

    def fail_physics(_task):
        raise RuntimeError("intentional test failure")

    pipeline.physicist = fail_physics
    first = pipeline.run("3014117")
    assert first.status == "failed"

    resumed = InvestigationPipeline(connection, 2000, 3500)

    def must_not_run(_task):
        raise AssertionError("A terminal failed investigation must not rerun agents.")

    resumed.physicist = must_not_run
    resumed.checker = must_not_run
    second = resumed.run("3014117")

    assert second.status == "failed"
    assert second.verification_passed is False
    assert [result.task_id for result in second.results] == [
        result.task_id for result in first.results
    ]
    connection.close()


def test_failed_investigation_with_successful_task_history_is_rejected(asteroid_data):
    from aegis_neo.database import update_investigation_status

    connection = make_connection()
    asteroid = asteroid_from_nasa(copy.deepcopy(asteroid_data))
    save_asteroid(connection, asteroid)
    register_investigation(connection, asteroid.id)
    first = InvestigationPipeline(connection, 2000, 3500).run(asteroid.id)
    assert first.status == "completed"

    assert update_investigation_status(
        connection, first.investigation_id, "failed"
    )
    with pytest.raises(RuntimeError, match="marked failed"):
        InvestigationPipeline(connection, 2000, 3500).run(asteroid.id)
    connection.close()


def test_completed_investigation_with_failed_task_history_is_rejected():
    from aegis_neo.database import update_investigation_status

    connection = make_connection()
    register_investigation(connection)
    pipeline = InvestigationPipeline(connection, 2000, 3500)

    def fail_physics(_task):
        raise RuntimeError("intentional test failure")

    pipeline.physicist = fail_physics
    failed = pipeline.run("3014117")
    assert failed.status == "failed"
    assert update_investigation_status(
        connection, failed.investigation_id, "completed"
    )

    with pytest.raises(RuntimeError, match="marked completed"):
        InvestigationPipeline(connection, 2000, 3500).run("3014117")
    connection.close()


def test_recovery_propagates_persisted_physics_failure_to_pending_checker():
    from aegis_neo.agents.contracts import TaskRequest, TaskResult
    from aegis_neo.database import create_task, save_task_result

    connection = make_connection()
    register_investigation(connection)
    investigation_id = get_investigation(connection, "3014117")[0]
    physics_task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.PHYSICIST,
        objective="Build assessment",
        asteroid_id="3014117",
    )
    create_task(connection, physics_task)
    checker_task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.CHECKER,
        objective="Verify assessment",
        asteroid_id="3014117",
        depends_on_task_ids=[physics_task.task_id],
    )
    create_task(connection, checker_task)
    physics_failure = TaskResult(
        task_id=physics_task.task_id,
        investigation_id=investigation_id,
        agent=AgentRole.PHYSICIST,
        status=TaskStatus.FAILED,
        summary="Physics task failed.",
        error="Persisted failure before restart.",
    )
    save_task_result(connection, physics_failure)

    pipeline = InvestigationPipeline(connection, 2000, 3500)

    def checker_must_not_run(_task):
        raise AssertionError("Checker must be blocked by the failed dependency.")

    pipeline.checker = checker_must_not_run
    summary = pipeline.run("3014117")

    assert summary.status == "failed"
    assert [result.task_id for result in summary.results] == [
        physics_task.task_id, checker_task.task_id
    ]
    assert summary.results[0].status == TaskStatus.FAILED
    assert summary.results[1].status == TaskStatus.FAILED
    assert "blocked because dependency" in summary.results[1].error
    connection.close()


def test_terminal_task_without_result_is_rejected_during_recovery():
    from aegis_neo.agents.contracts import TaskRequest
    from aegis_neo.database import create_task

    connection = make_connection()
    register_investigation(connection)
    investigation_id = get_investigation(connection, "3014117")[0]
    task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.PHYSICIST,
        objective="Build assessment",
        asteroid_id="3014117",
    )
    create_task(connection, task)
    connection.execute(
        "UPDATE agent_tasks SET status = 'completed', completed_at = ? WHERE task_id = ?",
        ("2026-12-16T12:00:00+00:00", task.task_id),
    )
    connection.commit()

    with pytest.raises(RuntimeError, match="has no persisted result"):
        InvestigationPipeline(connection, 2000, 3500).run("3014117")
    connection.close()


def test_incomplete_active_task_graph_is_rejected_before_agent_execution():
    from aegis_neo.agents.contracts import TaskRequest
    from aegis_neo.database import create_task

    connection = make_connection()
    register_investigation(connection)
    investigation_id = get_investigation(connection, "3014117")[0]
    physics_task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.PHYSICIST,
        objective="Build assessment",
        asteroid_id="3014117",
    )
    create_task(connection, physics_task)

    pipeline = InvestigationPipeline(connection, 2000, 3500)

    def must_not_run(_task):
        raise AssertionError("An incomplete task graph must not execute.")

    pipeline.physicist = must_not_run
    with pytest.raises(RuntimeError, match="does not match the required"):
        pipeline.run("3014117")

    assert get_tasks_for_investigation(connection, investigation_id)[0]["status"] == "pending"
    connection.close()
