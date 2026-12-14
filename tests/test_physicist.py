import copy
import sqlite3

import pytest

from aegis_neo.agents.contracts import (
    AgentRole,
    TaskRequest,
    TaskStatus,
)
from aegis_neo.agents.physicist import PhysicistAgent
from aegis_neo.database import (
    create_database,
    create_investigation,
    save_asteroid,
)
from aegis_neo.models import asteroid_from_nasa
from aegis_neo.orchestration.orchestrator import Orchestrator
from aegis_neo.orchestration.state import InvestigationState


def make_connection():
    connection = sqlite3.connect(":memory:")
    create_database(connection)
    return connection


def register_candidate(connection, asteroid):
    save_asteroid(connection, asteroid)
    investigation_id = "investigation-001"
    created = create_investigation(
        connection=connection,
        investigation_id=investigation_id,
        asteroid_id=asteroid.id,
        asteroid_name=asteroid.name,
        screening_decision="ANALYZE",
        screening_rule_id="NASA_PHA_TRUE",
    )
    assert created is True
    return investigation_id


def make_task(asteroid_id, investigation_id, role=AgentRole.PHYSICIST):
    return TaskRequest(
        investigation_id=investigation_id,
        assigned_to=role,
        objective="Calculate the asteroid's physical screening estimates.",
        asteroid_id=asteroid_id,
    )


def test_physicist_builds_assessment_from_persisted_observations(asteroid_data):
    connection = make_connection()
    asteroid = asteroid_from_nasa(asteroid_data)
    investigation_id = register_candidate(connection, asteroid)
    task = make_task(asteroid.id, investigation_id)

    result = PhysicistAgent(connection, 2000, 3500)(task)

    assert result.status == TaskStatus.COMPLETED
    assert result.agent == AgentRole.PHYSICIST
    assert result.task_id == task.task_id
    assert result.investigation_id == investigation_id
    assert result.output_data["asteroid_id"] == asteroid.id
    assert result.output_data["assessment"]["values"]["diameter"]["source"] == "NASA NEO API"
    assert result.output_data["assessment"]["values"]["density"]["value"]["minimum"] == 2000
    assert result.output_data["assessment"]["values"]["kinetic_energy"]["depends_on"] == [
        "mass",
        "relative_velocity",
    ]
    assert result.evidence
    connection.close()


def test_physicist_rejects_task_for_another_agent(asteroid_data):
    connection = make_connection()
    asteroid = asteroid_from_nasa(asteroid_data)
    investigation_id = register_candidate(connection, asteroid)
    task = make_task(asteroid.id, investigation_id, AgentRole.SPOTTER)

    with pytest.raises(ValueError, match="PHYSICIST"):
        PhysicistAgent(connection, 2000, 3500)(task)
    connection.close()


def test_physicist_rejects_task_without_asteroid_id():
    connection = make_connection()
    task = TaskRequest(
        investigation_id="investigation-001",
        assigned_to=AgentRole.PHYSICIST,
        objective="Calculate physical properties.",
    )

    with pytest.raises(ValueError, match="asteroid ID"):
        PhysicistAgent(connection, 2000, 3500)(task)
    connection.close()


def test_physicist_rejects_missing_investigation(asteroid_data):
    connection = make_connection()
    asteroid = asteroid_from_nasa(asteroid_data)
    save_asteroid(connection, asteroid)
    task = make_task(asteroid.id, "missing-investigation")

    with pytest.raises(ValueError, match="No investigation exists"):
        PhysicistAgent(connection, 2000, 3500)(task)
    connection.close()


def test_physicist_rejects_mismatched_investigation_id(asteroid_data):
    connection = make_connection()
    asteroid = asteroid_from_nasa(asteroid_data)
    register_candidate(connection, asteroid)
    task = make_task(asteroid.id, "different-investigation")

    with pytest.raises(ValueError, match="does not match"):
        PhysicistAgent(connection, 2000, 3500)(task)
    connection.close()


def test_physicist_rejects_missing_stored_asteroid(asteroid_data):
    connection = make_connection()
    asteroid = asteroid_from_nasa(asteroid_data)
    investigation_id = register_candidate(connection, asteroid)
    connection.execute(
        "DELETE FROM asteroid_approaches WHERE asteroid_id = ?",
        (asteroid.id,),
    )
    connection.commit()
    task = make_task(asteroid.id, investigation_id)

    with pytest.raises(ValueError, match="No stored asteroid observations"):
        PhysicistAgent(connection, 2000, 3500)(task)
    connection.close()


def test_physicist_uses_earliest_stored_approach(asteroid_data):
    connection = make_connection()
    later_data = copy.deepcopy(asteroid_data)
    later_data["close_approach_data"][0]["close_approach_date"] = "2027-10-07"
    later_data["close_approach_data"][0]["close_approach_date_full"] = "2027-Oct-07 04:47"
    later_data["close_approach_data"][0]["relative_velocity"]["kilometers_per_second"] = "100"

    asteroid = asteroid_from_nasa(asteroid_data)
    later_asteroid = asteroid_from_nasa(later_data)
    save_asteroid(connection, asteroid)
    save_asteroid(connection, later_asteroid)
    investigation_id = create_investigation(
        connection,
        "investigation-001",
        asteroid.id,
        asteroid.name,
        "ANALYZE",
        "NASA_PHA_TRUE",
    )
    assert investigation_id is True
    task = make_task(asteroid.id, "investigation-001")

    result = PhysicistAgent(connection, 2000, 3500)(task)

    assert result.output_data["approach"]["close_approach_date"] == "2026-10-07"
    assert result.output_data["assessment"]["values"]["relative_velocity"]["value"] == pytest.approx(22.4570616813)
    connection.close()


def test_physicist_rejects_invalid_density_range():
    connection = make_connection()

    with pytest.raises(ValueError, match="cannot exceed"):
        PhysicistAgent(connection, 3500, 2000)
    connection.close()


def test_physicist_executes_through_orchestrator(asteroid_data):
    connection = make_connection()
    asteroid = asteroid_from_nasa(asteroid_data)
    investigation_id = register_candidate(connection, asteroid)
    state = InvestigationState(
        investigation_id=investigation_id,
        asteroid_id=asteroid.id,
        asteroid_name=asteroid.name,
    )
    task = make_task(asteroid.id, investigation_id)
    state.add_task(task)

    orchestrator = Orchestrator(state)
    orchestrator.register_agent(
        AgentRole.PHYSICIST,
        PhysicistAgent(connection, 2000, 3500),
    )
    result = orchestrator.run_next()

    assert result.status == TaskStatus.COMPLETED
    assert result.agent == AgentRole.PHYSICIST
    assert state.pending_tasks == []
    assert state.completed_tasks == [result]
    connection.close()


@pytest.mark.parametrize(
    "minimum,maximum",
    [(0, 1000), (1000, 0), (float("nan"), 1000), (1000, float("inf"))],
)
def test_physicist_rejects_non_positive_or_non_finite_density(minimum, maximum):
    connection = make_connection()

    with pytest.raises(ValueError):
        PhysicistAgent(connection, minimum, maximum)
    connection.close()
