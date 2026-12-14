import copy
import sqlite3

import pytest

from aegis_neo.agents.contracts import AgentRole, TaskRequest, TaskStatus
from aegis_neo.agents.checker import CheckerAgent
from aegis_neo.agents.physicist import PhysicistAgent
from aegis_neo.database import create_database, create_investigation, save_asteroid
from aegis_neo.models import asteroid_from_nasa
from aegis_neo.orchestration.orchestrator import Orchestrator
from aegis_neo.orchestration.state import InvestigationState


def make_connection():
    connection = sqlite3.connect(":memory:")
    create_database(connection)
    return connection


def prepare(asteroid_data):
    connection = make_connection()
    asteroid = asteroid_from_nasa(copy.deepcopy(asteroid_data))
    save_asteroid(connection, asteroid)
    investigation_id = "investigation-checker-001"
    assert create_investigation(
        connection, investigation_id, asteroid.id, asteroid.name,
        "ANALYZE", "NASA_PHA_TRUE",
    )
    physics_task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.PHYSICIST,
        objective="Build physical assessment.",
        asteroid_id=asteroid.id,
    )
    physics_result = PhysicistAgent(connection, 2000, 3500)(physics_task)
    checker_input = {
        "asteroid_id": physics_result.output_data["asteroid_id"],
        "assessment": physics_result.output_data["assessment"],
        "approach": physics_result.output_data["approach"],
    }
    checker_task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.CHECKER,
        objective="Independently verify physical assessment.",
        asteroid_id=asteroid.id,
        input_data=checker_input,
    )
    return connection, asteroid, investigation_id, checker_task


def test_checker_accepts_valid_physicist_assessment(asteroid_data):
    connection, asteroid, _, task = prepare(asteroid_data)
    result = CheckerAgent(connection)(task)
    assert result.status == TaskStatus.COMPLETED
    assert result.agent == AgentRole.CHECKER
    assert result.output_data["passed"] is True
    assert all(item["passed"] for item in result.output_data["checks"])
    connection.close()


def test_checker_detects_corrupted_energy(asteroid_data):
    connection, _, _, task = prepare(asteroid_data)
    task.input_data["assessment"]["values"]["kinetic_energy"]["value"]["minimum"] *= 2
    result = CheckerAgent(connection)(task)
    assert result.output_data["passed"] is False
    assert any(item["name"] == "kinetic_energy" and not item["passed"]
               for item in result.output_data["checks"])
    connection.close()


def test_checker_detects_observation_changed_after_physics(asteroid_data):
    connection, _, _, task = prepare(asteroid_data)
    task.input_data["assessment"]["values"]["diameter"]["value"]["minimum"] *= 1.5
    result = CheckerAgent(connection)(task)
    assert result.output_data["passed"] is False
    assert any(item["name"] == "observation:diameter" and not item["passed"]
               for item in result.output_data["checks"])
    connection.close()


def test_checker_detects_wrong_velocity_from_persisted_observation(asteroid_data):
    connection, _, _, task = prepare(asteroid_data)
    task.input_data["assessment"]["values"]["relative_velocity"]["value"] *= 2
    result = CheckerAgent(connection)(task)
    assert result.output_data["passed"] is False
    assert any(item["name"] == "observation:relative_velocity" and not item["passed"]
               for item in result.output_data["checks"])
    connection.close()


def test_checker_detects_missing_dependency(asteroid_data):
    connection, _, _, task = prepare(asteroid_data)
    task.input_data["assessment"]["values"]["volume"]["depends_on"] = []
    result = CheckerAgent(connection)(task)
    assert result.output_data["passed"] is False
    assert any(item["name"] == "provenance:volume" and not item["passed"]
               for item in result.output_data["checks"])
    connection.close()


def test_checker_detects_invalid_density_assumption(asteroid_data):
    connection, _, _, task = prepare(asteroid_data)
    task.input_data["assessment"]["values"]["density"]["value"]["minimum"] = 0
    result = CheckerAgent(connection)(task)
    assert result.output_data["passed"] is False
    assert any(item["name"] == "range:density" and not item["passed"]
               for item in result.output_data["checks"])
    connection.close()


def test_checker_detects_wrong_selected_approach(asteroid_data):
    connection, _, _, task = prepare(asteroid_data)
    task.input_data["approach"]["close_approach_date"] = "1900-01-01"
    result = CheckerAgent(connection)(task)
    assert result.output_data["passed"] is False
    assert any(item["name"] == "observation:approach_date" and not item["passed"]
               for item in result.output_data["checks"])
    connection.close()


def test_checker_rejects_wrong_task_role(asteroid_data):
    connection, _, _, task = prepare(asteroid_data)
    task.assigned_to = AgentRole.PHYSICIST
    with pytest.raises(ValueError, match="CHECKER"):
        CheckerAgent(connection)(task)
    connection.close()


def test_checker_rejects_missing_assessment(asteroid_data):
    connection, _, _, task = prepare(asteroid_data)
    task.input_data = {}
    with pytest.raises(ValueError, match="serialized assessment"):
        CheckerAgent(connection)(task)
    connection.close()


def test_checker_rejects_mismatched_investigation(asteroid_data):
    connection, _, _, task = prepare(asteroid_data)
    task.investigation_id = "different-investigation"
    with pytest.raises(ValueError, match="does not match"):
        CheckerAgent(connection)(task)
    connection.close()


def test_checker_executes_through_orchestrator(asteroid_data):
    connection, asteroid, investigation_id, task = prepare(asteroid_data)
    state = InvestigationState(
        investigation_id=investigation_id,
        asteroid_id=asteroid.id,
        asteroid_name=asteroid.name,
    )
    state.add_task(task)
    orchestrator = Orchestrator(state)
    orchestrator.register_agent(AgentRole.CHECKER, CheckerAgent(connection))
    result = orchestrator.run_next()
    assert result.status == TaskStatus.COMPLETED
    assert result.output_data["passed"] is True
    assert state.pending_tasks == []
    assert state.completed_tasks == [result]
    connection.close()
