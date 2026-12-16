import sqlite3

import pytest

from aegis_neo.agents.contracts import AgentRole, TaskRequest, TaskResult, TaskStatus
from aegis_neo.database import (
    create_database,
    create_investigation,
    create_task,
    get_task,
    get_task_dependencies,
    get_task_result,
    get_tasks_for_investigation,
    save_task_result,
    update_task_status,
)


def make_connection():
    connection = sqlite3.connect(":memory:")
    create_database(connection)
    create_investigation(
        connection, "investigation-001", "3014117", "1998 SL36",
        "ANALYZE", "test_rule",
    )
    return connection


def test_create_and_retrieve_task_with_dependencies():
    connection = make_connection()
    first = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.PHYSICIST,
        objective="Build assessment",
        asteroid_id="3014117",
    )
    create_task(connection, first)
    second = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.CHECKER,
        objective="Verify assessment",
        asteroid_id="3014117",
        depends_on_task_ids=[first.task_id],
    )
    create_task(connection, second)

    stored = get_task(connection, second.task_id)
    assert stored["assigned_to"] == "checker"
    assert stored["status"] == "pending"
    assert stored["input_data"] == {}
    assert get_task_dependencies(connection, second.task_id) == [first.task_id]
    assert len(get_tasks_for_investigation(connection, "investigation-001")) == 2
    connection.close()


def test_task_dependency_cannot_cross_investigations():
    connection = make_connection()
    create_investigation(
        connection, "investigation-002", "999", "Other asteroid",
        "ANALYZE", "test_rule",
    )
    first = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.PHYSICIST,
        objective="Build assessment",
    )
    create_task(connection, first)
    invalid = TaskRequest(
        investigation_id="investigation-002",
        assigned_to=AgentRole.CHECKER,
        objective="Verify assessment",
        depends_on_task_ids=[first.task_id],
    )
    with pytest.raises(ValueError, match="Could not persist task"):
        create_task(connection, invalid)
    assert get_task(connection, invalid.task_id) is None
    connection.close()


def test_save_task_result_atomically_completes_task():
    connection = make_connection()
    task = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.PHYSICIST,
        objective="Build assessment",
    )
    create_task(connection, task)
    assert update_task_status(connection, task.task_id, "running") is True

    result = TaskResult(
        task_id=task.task_id,
        investigation_id=task.investigation_id,
        agent=task.assigned_to,
        status=TaskStatus.COMPLETED,
        summary="Assessment built.",
        output_data={"mass_min_kg": 12.5},
        evidence=["diameter observation"],
    )
    save_task_result(connection, result)

    stored_task = get_task(connection, task.task_id)
    stored_result = get_task_result(connection, task.task_id)
    assert stored_task["status"] == "completed"
    assert stored_task["started_at"] is not None
    assert stored_task["completed_at"] is not None
    assert stored_result["output_data"] == {"mass_min_kg": 12.5}
    assert stored_result["evidence"] == ["diameter observation"]
    connection.close()


def test_result_persistence_rolls_back_if_task_is_not_active():
    connection = make_connection()
    task = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.PHYSICIST,
        objective="Build assessment",
    )
    create_task(connection, task)
    result = TaskResult(
        task_id=task.task_id,
        investigation_id=task.investigation_id,
        agent=task.assigned_to,
        status=TaskStatus.COMPLETED,
        summary="Assessment built.",
    )
    # A newly persisted task is pending, so this is valid and transitions it.
    save_task_result(connection, result)
    with pytest.raises(ValueError, match="not in an active state"):
        save_task_result(connection, result)
    assert get_task(connection, task.task_id)["status"] == "completed"
    assert get_task_result(connection, task.task_id) is not None
    connection.close()


def test_update_task_status_rejects_invalid_status():
    connection = make_connection()
    task = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.PHYSICIST,
        objective="Build assessment",
    )
    create_task(connection, task)
    with pytest.raises(ValueError, match="Invalid task status"):
        update_task_status(connection, task.task_id, "unknown")
    connection.close()


def test_reset_interrupted_tasks_returns_only_running_tasks_to_pending():
    connection = make_connection()
    running = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.PHYSICIST,
        objective="Recover interrupted work",
    )
    pending = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.CHECKER,
        objective="Remain pending",
    )
    future_side_effect_task = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.RESEARCHER,
        objective="Do not retry without an explicit policy",
    )
    create_task(connection, running)
    create_task(connection, pending)
    create_task(connection, future_side_effect_task)
    assert update_task_status(connection, running.task_id, "running")
    assert update_task_status(connection, future_side_effect_task.task_id, "running")

    from aegis_neo.database import reset_interrupted_tasks

    assert reset_interrupted_tasks(connection, "investigation-001") == 1
    assert get_task(connection, running.task_id)["status"] == "pending"
    assert get_task(connection, running.task_id)["started_at"] is None
    assert get_task(connection, pending.task_id)["status"] == "pending"
    assert get_task(connection, future_side_effect_task.task_id)["status"] == "running"
    assert reset_interrupted_tasks(connection, "investigation-001") == 0
    connection.close()


def test_result_transaction_rolls_back_when_result_insert_fails():
    connection = make_connection()
    task = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.PHYSICIST,
        objective="Build assessment",
    )
    create_task(connection, task)
    assert update_task_status(connection, task.task_id, "running")

    connection.execute(
        """
        CREATE TRIGGER reject_task_result_insert
        BEFORE INSERT ON agent_task_results
        BEGIN
            SELECT RAISE(ABORT, 'simulated result-storage failure');
        END;
        """
    )
    result = TaskResult(
        task_id=task.task_id,
        investigation_id=task.investigation_id,
        agent=task.assigned_to,
        status=TaskStatus.COMPLETED,
        summary="Assessment built.",
    )

    with pytest.raises(sqlite3.IntegrityError, match="simulated result-storage failure"):
        save_task_result(connection, result)

    # The status update and result insert share one transaction: neither half
    # of the attempted completion may survive the trigger failure.
    assert get_task(connection, task.task_id)["status"] == "running"
    assert get_task_result(connection, task.task_id) is None
    connection.close()


def test_create_task_batch_rolls_back_entire_graph_on_dependency_failure():
    from aegis_neo.database import create_tasks

    connection = make_connection()
    physics = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.PHYSICIST,
        objective="Build assessment",
    )
    checker = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.CHECKER,
        objective="Verify assessment",
        depends_on_task_ids=["missing-dependency"],
    )

    with pytest.raises(ValueError, match="Could not persist task batch"):
        create_tasks(connection, [physics, checker])

    assert get_tasks_for_investigation(connection, "investigation-001") == []
    connection.close()
