import copy
import sqlite3

from aegis_neo.agents.checker import CheckerAgent
from aegis_neo.agents.contracts import AgentRole, TaskRequest, TaskStatus
from aegis_neo.agents.physicist import PhysicistAgent
from aegis_neo.database import create_database, create_investigation, save_asteroid
from aegis_neo.models import asteroid_from_nasa
from aegis_neo.orchestration.orchestrator import Orchestrator
from aegis_neo.orchestration.state import InvestigationState


def test_physicist_then_checker_pipeline(asteroid_data):
    connection = sqlite3.connect(":memory:")
    create_database(connection)

    asteroid = asteroid_from_nasa(copy.deepcopy(asteroid_data))
    save_asteroid(connection, asteroid)
    investigation_id = "investigation-pipeline-001"
    assert create_investigation(
        connection,
        investigation_id,
        asteroid.id,
        asteroid.name,
        "ANALYZE",
        "NASA_PHA_TRUE",
    )

    state = InvestigationState(
        investigation_id=investigation_id,
        asteroid_id=asteroid.id,
        asteroid_name=asteroid.name,
    )
    physics_task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.PHYSICIST,
        objective="Build a traceable physical assessment.",
        asteroid_id=asteroid.id,
    )
    state.add_task(physics_task)

    checker_task = TaskRequest(
        investigation_id=investigation_id,
        assigned_to=AgentRole.CHECKER,
        objective="Independently verify the Physicist assessment.",
        asteroid_id=asteroid.id,
        depends_on_task_ids=[physics_task.task_id],
    )
    state.add_task(checker_task)

    orchestrator = Orchestrator(state)
    orchestrator.register_agent(
        AgentRole.PHYSICIST,
        PhysicistAgent(connection, 2000, 3500),
    )
    orchestrator.register_agent(
        AgentRole.CHECKER,
        CheckerAgent(connection),
    )

    results = orchestrator.run_all()

    assert len(results) == 2
    assert results[0].agent == AgentRole.PHYSICIST
    assert results[0].status == TaskStatus.COMPLETED
    assert results[1].agent == AgentRole.CHECKER
    assert results[1].status == TaskStatus.COMPLETED
    assert results[1].output_data["passed"] is True
    assert state.pending_tasks == []
    assert len(state.completed_tasks) == 2

    connection.close()
