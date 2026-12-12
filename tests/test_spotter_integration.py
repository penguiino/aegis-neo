
from aegis_neo.agents.contracts import (
    AgentRole,
    TaskRequest,
    TaskStatus,
)
from aegis_neo.agents.spotter import SpotterAgent
from aegis_neo.models import asteroid_from_nasa
from aegis_neo.orchestration.orchestrator import Orchestrator
from aegis_neo.orchestration.state import InvestigationState


def test_spotter_executes_through_orchestrator(asteroid_data):
    # 1. Reconstruct the asteroid model from NASA data.
    asteroid = asteroid_from_nasa(asteroid_data)

    # 2. Create an investigation for this asteroid.
    state = InvestigationState(
        asteroid_id=asteroid.id,
        asteroid_name=asteroid.name,
    )

    # 3. Create a task belonging to this investigation.
    task = TaskRequest(
        investigation_id=state.investigation_id,
        assigned_to=AgentRole.SPOTTER,
        objective="Screen asteroid candidate.",
        asteroid_id=asteroid.id,
        input_data={
            "asteroid": asteroid.model_dump(mode="json")
        },
    )

    state.add_task(task)

    # 4. Register the Spotter with the Orchestrator.
    orchestrator = Orchestrator(state)
    orchestrator.register_agent(
        AgentRole.SPOTTER,
        SpotterAgent(),
    )

    # 5. Execute the pending task.
    result = orchestrator.run_next()

    # 6. Verify the execution result.
    assert result.status == TaskStatus.COMPLETED
    assert result.agent == AgentRole.SPOTTER
    assert result.investigation_id == state.investigation_id

    # 7. Verify the investigation state was updated.
    assert len(state.pending_tasks) == 0
    assert len(state.completed_tasks) == 1
    assert state.completed_tasks[0].task_id == task.task_id

    # 8. Verify the Spotter actually screened the asteroid.
    assert result.output_data["asteroid_id"] == asteroid.id
    assert result.output_data["decision"] == "ANALYZE"
