import pytest
import sqlite3

from aegis_neo.database import (
    create_database,
    create_investigation,
    get_all_asteroid_rows,
    get_asteroid,
    get_asteroid_rows,
    get_asteroids,
    get_investigation,
    save_asteroid,
    update_investigation_status,
)
from aegis_neo.database_models import (
    asteroid_from_database_row,
    asteroids_from_database_rows,
)

from aegis_neo.models import asteroid_from_nasa
from tests.conftest import make_asteroid_data


def make_connection():
    connection = sqlite3.connect(":memory:")
    create_database(connection)
    return connection


def test_save_and_retrieve_asteroid(asteroid_data):
    connection = make_connection()
    asteroid = asteroid_from_nasa(asteroid_data)

    save_asteroid(connection, asteroid)

    assert len(get_asteroids(connection)) == 1
    row = get_asteroid(connection, asteroid.id)
    assert row is not None
    reconstructed = asteroid_from_database_row(row)
    assert reconstructed.id == asteroid.id
    assert reconstructed.name == asteroid.name
    assert reconstructed.close_approach_data[0].close_approach_date == "2026-10-07"
    connection.close()


def test_reconstruction_groups_multiple_approaches_for_one_asteroid(asteroid_data):
    connection = make_connection()
    first = asteroid_from_nasa(asteroid_data)
    second_data = make_asteroid_data(approach_date="2027-10-07")
    second_data["close_approach_data"][0]["miss_distance"]["kilometers"] = "123456"
    second = asteroid_from_nasa(second_data)

    save_asteroid(connection, first)
    save_asteroid(connection, second)

    rows = get_all_asteroid_rows(connection)
    asteroids = asteroids_from_database_rows(rows)

    assert len(rows) == 2
    assert len(asteroids) == 1
    assert asteroids[0].id == first.id
    assert [a.close_approach_date for a in asteroids[0].close_approach_data] == [
        "2026-10-07",
        "2027-10-07",
    ]
    assert asteroids[0].close_approach_data[1].miss_distance.kilometers == 123456
    assert len(get_asteroid_rows(connection, first.id)) == 2
    connection.close()


def test_saving_same_approach_updates_existing_record(asteroid_data):
    connection = make_connection()
    asteroid = asteroid_from_nasa(asteroid_data)
    save_asteroid(connection, asteroid)

    asteroid.estimated_diameter.estimated_diameter_min = 300
    save_asteroid(connection, asteroid)

    rows = get_asteroids(connection)
    assert len(rows) == 1
    assert rows[0][3] == 300
    connection.close()

def test_create_investigation():
    connection = make_connection()

    created = create_investigation(
        connection=connection,
        investigation_id="investigation-001",
        asteroid_id="3014117",
        asteroid_name="1998 SL36",
        screening_decision="ANALYZE",
        screening_rule_id="potentially_hazardous",
    )

    assert created is True

    connection.close()


def test_prevent_duplicate_investigation_for_same_asteroid():
    connection = make_connection()

    first_created = create_investigation(
        connection,
        "investigation-001",
        "3014117",
        "1998 SL36",
        "ANALYZE",
        "potentially_hazardous",
    )

    second_created = create_investigation(
        connection,
        "investigation-002",
        "3014117",
        "1998 SL36",
        "ANALYZE",
        "potentially_hazardous",
    )

    assert first_created is True
    assert second_created is False

    connection.close()


def test_get_investigation():
    connection = make_connection()

    create_investigation(
        connection,
        "investigation-001",
        "3014117",
        "1998 SL36",
        "ANALYZE",
        "potentially_hazardous",
    )

    investigation = get_investigation(connection, "3014117")

    assert investigation is not None
    assert investigation[0] == "investigation-001"
    assert investigation[1] == "3014117"
    assert investigation[2] == "1998 SL36"
    assert investigation[3] == "discovered"
    assert investigation[4] == "ANALYZE"
    assert investigation[5] == "potentially_hazardous"

    connection.close()


def test_update_investigation_status():
    connection = make_connection()

    create_investigation(
        connection,
        "investigation-001",
        "3014117",
        "1998 SL36",
        "ANALYZE",
        "potentially_hazardous",
    )

    updated = update_investigation_status(
        connection,
        "investigation-001",
        "in_progress",
    )

    investigation = get_investigation(connection, "3014117")

    assert updated is True
    assert investigation[3] == "in_progress"

    connection.close()


def test_reject_invalid_investigation_status():
    connection = make_connection()

    create_investigation(
        connection,
        "investigation-001",
        "3014117",
        "1998 SL36",
        "ANALYZE",
        "potentially_hazardous",
    )

    with pytest.raises(ValueError):
        update_investigation_status(
            connection,
            "investigation-001",
            "unknown_status",
        )

    connection.close()


def test_update_nonexistent_investigation_returns_false():
    connection = make_connection()

    updated = update_investigation_status(
        connection,
        "nonexistent-investigation",
        "completed",
    )

    assert updated is False

    connection.close()
