import sqlite3

from aegis_neo.database import (
    create_database,
    get_all_asteroid_rows,
    get_asteroid,
    get_asteroid_rows,
    get_asteroids,
    save_asteroid,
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
