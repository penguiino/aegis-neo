
import pytest

from aegis_neo.agents.contracts import (
    AgentRole,
    TaskRequest,
    TaskStatus,
)
from aegis_neo.agents.spotter import SpotterAgent
from aegis_neo.models import asteroid_from_nasa


def make_spotter_task(asteroid_data):
    return TaskRequest(
        investigation_id="test-investigation",
        assigned_to=AgentRole.SPOTTER,
        objective="Screen asteroid candidate.",
        asteroid_id=asteroid_data["id"],
        input_data={
            "asteroid": asteroid_from_nasa(
                asteroid_data
            ).model_dump(mode="json")
        },
    )


def test_spotter_analyzes_potentially_hazardous_asteroid(
    asteroid_data,
):
    task = make_spotter_task(asteroid_data)

    result = SpotterAgent()(task)

    assert result.status == TaskStatus.COMPLETED
    assert result.agent == AgentRole.SPOTTER
    assert result.output_data["decision"] == "ANALYZE"
    assert result.output_data["rule_id"] == "NASA_PHA_TRUE"


def test_spotter_analyzes_sentry_object(asteroid_data):
    asteroid_data["is_potentially_hazardous_asteroid"] = False
    asteroid_data["is_sentry_object"] = True

    task = make_spotter_task(asteroid_data)

    result = SpotterAgent()(task)

    assert result.output_data["decision"] == "ANALYZE"
    assert result.output_data["rule_id"] == "NASA_SENTRY_TRUE"


def test_spotter_archives_unflagged_asteroid(asteroid_data):
    asteroid_data["is_potentially_hazardous_asteroid"] = False
    asteroid_data["is_sentry_object"] = False

    task = make_spotter_task(asteroid_data)

    result = SpotterAgent()(task)

    assert result.status == TaskStatus.COMPLETED
    assert result.output_data["decision"] == "ARCHIVE"
    assert result.output_data["rule_id"] == "NASA_NO_RISK_FLAGS"


def test_spotter_rejects_mismatched_asteroid_id(
    asteroid_data,
):
    task = make_spotter_task(asteroid_data)
    task.asteroid_id = "different-id"

    with pytest.raises(ValueError, match="does not match"):
        SpotterAgent()(task)


def test_spotter_rejects_missing_asteroid_data():
    task = TaskRequest(
        investigation_id="test-investigation",
        assigned_to=AgentRole.SPOTTER,
        objective="Screen asteroid candidate.",
        asteroid_id="3014117",
    )

    with pytest.raises(ValueError, match="asteroid data"):
        SpotterAgent()(task)


def test_spotter_rejects_task_for_another_agent(
    asteroid_data,
):
    task = make_spotter_task(asteroid_data)
    task.assigned_to = AgentRole.PHYSICIST

    with pytest.raises(ValueError, match="SPOTTER tasks"):
        SpotterAgent()(task)
