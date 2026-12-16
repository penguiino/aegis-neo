import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from aegis_neo.models import Asteroid


def create_database(connection: sqlite3.Connection) -> None:
    # Foreign-key enforcement is connection-local in SQLite.
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS asteroid_approaches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            asteroid_id TEXT NOT NULL,
            name TEXT NOT NULL,
            absolute_magnitude_h REAL NOT NULL,
            is_potentially_hazardous INTEGER NOT NULL,
            is_sentry INTEGER NOT NULL,
            diameter_min_m REAL NOT NULL,
            diameter_max_m REAL NOT NULL,
            approach_date TEXT NOT NULL,
            approach_date_full TEXT NOT NULL,
            epoch_date_close_approach INTEGER NOT NULL,
            miss_distance_km REAL NOT NULL,
            miss_distance_au REAL NOT NULL,
            miss_distance_lunar REAL NOT NULL,
            relative_velocity_km_h REAL NOT NULL,
            relative_velocity_km_s REAL NOT NULL,
            relative_velocity_mph REAL NOT NULL,
            orbiting_body TEXT NOT NULL,
            UNIQUE (asteroid_id, approach_date)
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS investigations (
            investigation_id TEXT PRIMARY KEY,
            asteroid_id TEXT NOT NULL UNIQUE,
            asteroid_name TEXT NOT NULL,
            status TEXT NOT NULL CHECK (
                status IN ('discovered', 'in_progress', 'completed', 'failed')
            ),
            screening_decision TEXT NOT NULL CHECK (screening_decision = 'ANALYZE'),
            screening_rule_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS agent_tasks (
            task_id TEXT PRIMARY KEY,
            investigation_id TEXT NOT NULL,
            assigned_to TEXT NOT NULL,
            objective TEXT NOT NULL,
            asteroid_id TEXT,
            input_data TEXT NOT NULL,
            status TEXT NOT NULL CHECK (
                status IN ('pending', 'running', 'completed', 'failed', 'rejected')
            ),
            created_at TEXT NOT NULL,
            started_at TEXT,
            completed_at TEXT,
            UNIQUE (task_id, investigation_id),
            FOREIGN KEY (investigation_id)
                REFERENCES investigations(investigation_id)
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS agent_task_dependencies (
            investigation_id TEXT NOT NULL,
            task_id TEXT NOT NULL,
            depends_on_task_id TEXT NOT NULL,
            PRIMARY KEY (task_id, depends_on_task_id),
            CHECK (task_id != depends_on_task_id),
            FOREIGN KEY (task_id, investigation_id)
                REFERENCES agent_tasks(task_id, investigation_id),
            FOREIGN KEY (depends_on_task_id, investigation_id)
                REFERENCES agent_tasks(task_id, investigation_id)
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS agent_task_results (
            task_id TEXT PRIMARY KEY,
            investigation_id TEXT NOT NULL,
            summary TEXT NOT NULL,
            output_data TEXT NOT NULL,
            evidence TEXT NOT NULL,
            error TEXT,
            recorded_at TEXT NOT NULL,
            FOREIGN KEY (task_id, investigation_id)
                REFERENCES agent_tasks(task_id, investigation_id)
        )
        """
    )
    connection.commit()


def save_asteroid(connection: sqlite3.Connection, asteroid: Asteroid) -> None:
    for approach in asteroid.close_approach_data:
        connection.execute(
            """
            INSERT INTO asteroid_approaches (
                asteroid_id, name, absolute_magnitude_h,
                is_potentially_hazardous, is_sentry, diameter_min_m,
                diameter_max_m, approach_date, approach_date_full,
                epoch_date_close_approach, miss_distance_km, miss_distance_au,
                miss_distance_lunar, relative_velocity_km_h,
                relative_velocity_km_s, relative_velocity_mph, orbiting_body
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (asteroid_id, approach_date) DO UPDATE SET
                name=excluded.name,
                absolute_magnitude_h=excluded.absolute_magnitude_h,
                is_potentially_hazardous=excluded.is_potentially_hazardous,
                is_sentry=excluded.is_sentry,
                diameter_min_m=excluded.diameter_min_m,
                diameter_max_m=excluded.diameter_max_m,
                approach_date_full=excluded.approach_date_full,
                epoch_date_close_approach=excluded.epoch_date_close_approach,
                miss_distance_km=excluded.miss_distance_km,
                miss_distance_au=excluded.miss_distance_au,
                miss_distance_lunar=excluded.miss_distance_lunar,
                relative_velocity_km_h=excluded.relative_velocity_km_h,
                relative_velocity_km_s=excluded.relative_velocity_km_s,
                relative_velocity_mph=excluded.relative_velocity_mph,
                orbiting_body=excluded.orbiting_body
            """,
            (
                asteroid.id, asteroid.name, asteroid.absolute_magnitude_h,
                int(asteroid.is_potentially_hazardous_asteroid),
                int(asteroid.is_sentry_object),
                asteroid.estimated_diameter.estimated_diameter_min,
                asteroid.estimated_diameter.estimated_diameter_max,
                approach.close_approach_date, approach.close_approach_date_full,
                approach.epoch_date_close_approach,
                approach.miss_distance.kilometers,
                approach.miss_distance.astronomical,
                approach.miss_distance.lunar,
                approach.relative_velocity.kilometers_per_hour,
                approach.relative_velocity.kilometers_per_second,
                approach.relative_velocity.miles_per_hour,
                approach.orbiting_body,
            ),
        )
    connection.commit()


def get_asteroids(connection: sqlite3.Connection) -> list[tuple]:
    return connection.execute(
        """
        SELECT asteroid_id, name, is_potentially_hazardous,
               diameter_min_m, diameter_max_m, approach_date,
               miss_distance_km, relative_velocity_km_s
        FROM asteroid_approaches ORDER BY asteroid_id, approach_date
        """
    ).fetchall()


def get_asteroid(connection: sqlite3.Connection, asteroid_id: str) -> tuple | None:
    return connection.execute(
        """
        SELECT asteroid_id, name, absolute_magnitude_h,
               is_potentially_hazardous, is_sentry, diameter_min_m,
               diameter_max_m, approach_date, approach_date_full,
               epoch_date_close_approach, miss_distance_km, miss_distance_au,
               miss_distance_lunar, relative_velocity_km_h,
               relative_velocity_km_s, relative_velocity_mph, orbiting_body
        FROM asteroid_approaches WHERE asteroid_id = ?
        ORDER BY approach_date LIMIT 1
        """,
        (asteroid_id,),
    ).fetchone()


def get_all_asteroid_rows(connection: sqlite3.Connection) -> list[tuple]:
    return connection.execute(
        """
        SELECT asteroid_id, name, absolute_magnitude_h,
               is_potentially_hazardous, is_sentry, diameter_min_m,
               diameter_max_m, approach_date, approach_date_full,
               epoch_date_close_approach, miss_distance_km, miss_distance_au,
               miss_distance_lunar, relative_velocity_km_h,
               relative_velocity_km_s, relative_velocity_mph, orbiting_body
        FROM asteroid_approaches ORDER BY asteroid_id, approach_date
        """
    ).fetchall()


def get_asteroid_rows(connection: sqlite3.Connection, asteroid_id: str) -> list[tuple]:
    return connection.execute(
        """
        SELECT asteroid_id, name, absolute_magnitude_h,
               is_potentially_hazardous, is_sentry, diameter_min_m,
               diameter_max_m, approach_date, approach_date_full,
               epoch_date_close_approach, miss_distance_km, miss_distance_au,
               miss_distance_lunar, relative_velocity_km_h,
               relative_velocity_km_s, relative_velocity_mph, orbiting_body
        FROM asteroid_approaches WHERE asteroid_id = ? ORDER BY approach_date
        """,
        (asteroid_id,),
    ).fetchall()


def create_investigation(
    connection: sqlite3.Connection, investigation_id: str, asteroid_id: str,
    asteroid_name: str, screening_decision: str, screening_rule_id: str,
) -> bool:
    now = datetime.now(timezone.utc).isoformat()
    cursor = connection.execute(
        """
        INSERT OR IGNORE INTO investigations (
            investigation_id, asteroid_id, asteroid_name, status,
            screening_decision, screening_rule_id, created_at, updated_at
        ) VALUES (?, ?, ?, 'discovered', ?, ?, ?, ?)
        """,
        (investigation_id, asteroid_id, asteroid_name, screening_decision,
         screening_rule_id, now, now),
    )
    connection.commit()
    return cursor.rowcount == 1


def get_investigation(connection: sqlite3.Connection, asteroid_id: str) -> tuple | None:
    return connection.execute(
        """
        SELECT investigation_id, asteroid_id, asteroid_name, status,
               screening_decision, screening_rule_id, created_at, updated_at
        FROM investigations WHERE asteroid_id = ?
        """,
        (asteroid_id,),
    ).fetchone()


def update_investigation_status(
    connection: sqlite3.Connection, investigation_id: str, status: str,
) -> bool:
    allowed = {"discovered", "in_progress", "completed", "failed"}
    if status not in allowed:
        raise ValueError(f"Invalid investigation status: {status}")
    cursor = connection.execute(
        """
        UPDATE investigations SET status = ?, updated_at = ?
        WHERE investigation_id = ?
        """,
        (status, datetime.now(timezone.utc).isoformat(), investigation_id),
    )
    connection.commit()
    return cursor.rowcount == 1


def create_task(connection: sqlite3.Connection, task: Any) -> None:
    """Persist one TaskRequest and its dependency edges atomically."""
    create_tasks(connection, [task])


def create_tasks(connection: sqlite3.Connection, tasks: list[Any]) -> None:
    """Persist a task graph as one transaction.

    All task rows are inserted before dependency edges so tasks in the same
    batch may depend on one another. Either the complete batch is committed,
    or none of it is persisted.
    """
    if not tasks:
        return

    try:
        with connection:
            for task in tasks:
                connection.execute(
                    """
                    INSERT INTO agent_tasks (
                        task_id, investigation_id, assigned_to, objective,
                        asteroid_id, input_data, status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
                    """,
                    (
                        task.task_id, task.investigation_id, task.assigned_to.value,
                        task.objective, task.asteroid_id,
                        json.dumps(task.input_data, sort_keys=True),
                        task.created_at.isoformat(),
                    ),
                )

            for task in tasks:
                for dependency_id in task.depends_on_task_ids:
                    connection.execute(
                        """
                        INSERT INTO agent_task_dependencies (
                            investigation_id, task_id, depends_on_task_id
                        ) VALUES (?, ?, ?)
                        """,
                        (task.investigation_id, task.task_id, dependency_id),
                    )
    except sqlite3.IntegrityError as exc:
        task_ids = [task.task_id for task in tasks]
        raise ValueError(
            f"Could not persist task batch {task_ids}: {exc}"
        ) from exc


def get_task(connection: sqlite3.Connection, task_id: str) -> dict | None:
    row = connection.execute(
        """
        SELECT task_id, investigation_id, assigned_to, objective, asteroid_id,
               input_data, status, created_at, started_at, completed_at
        FROM agent_tasks WHERE task_id = ?
        """,
        (task_id,),
    ).fetchone()
    if row is None:
        return None
    keys = (
        "task_id", "investigation_id", "assigned_to", "objective", "asteroid_id",
        "input_data", "status", "created_at", "started_at", "completed_at",
    )
    result = dict(zip(keys, row))
    result["input_data"] = json.loads(result["input_data"])
    return result


def get_tasks_for_investigation(
    connection: sqlite3.Connection, investigation_id: str,
) -> list[dict]:
    task_ids = connection.execute(
        """
        SELECT task_id FROM agent_tasks
        WHERE investigation_id = ? ORDER BY created_at, rowid
        """,
        (investigation_id,),
    ).fetchall()
    return [get_task(connection, row[0]) for row in task_ids]


def reset_interrupted_tasks(
    connection: sqlite3.Connection, investigation_id: str,
) -> int:
    """Return interrupted RUNNING tasks to PENDING for safe retry.

    Only the current read-only, deterministic Physicist and Checker agents are
    eligible. Other roles require an explicit idempotency/retry policy.
    """
    with connection:
        cursor = connection.execute(
            """
            UPDATE agent_tasks
            SET status = 'pending', started_at = NULL
            WHERE investigation_id = ? AND status = 'running'
              AND assigned_to IN ('physicist', 'checker')
            """,
            (investigation_id,),
        )
    return cursor.rowcount


def update_task_status(
    connection: sqlite3.Connection, task_id: str, status: str,
) -> bool:
    # Terminal states must be written together with a result by
    # save_task_result(); this function only starts a pending task.
    if status != "running":
        raise ValueError(f"Invalid task status for direct update: {status}")
    now = datetime.now(timezone.utc).isoformat()
    cursor = connection.execute(
        """
        UPDATE agent_tasks
        SET status = ?, started_at = COALESCE(started_at, ?)
        WHERE task_id = ? AND status = 'pending'
        """,
        (status, now, task_id),
    )
    connection.commit()
    return cursor.rowcount == 1


def save_task_result(connection: sqlite3.Connection, result: Any) -> None:
    """Atomically persist a terminal task status and its result payload."""
    if result.status.value not in {"completed", "failed", "rejected"}:
        raise ValueError("Only terminal task results can be persisted.")
    now = datetime.now(timezone.utc).isoformat()
    with connection:
        cursor = connection.execute(
            """
            UPDATE agent_tasks SET status = ?, completed_at = ?
            WHERE task_id = ? AND investigation_id = ?
              AND status IN ('pending', 'running')
            """,
            (
                result.status.value, result.completed_at.isoformat(),
                result.task_id, result.investigation_id,
            ),
        )
        if cursor.rowcount != 1:
            raise ValueError(
                f"Task {result.task_id} is missing or is not in an active state."
            )
        connection.execute(
            """
            INSERT INTO agent_task_results (
                task_id, investigation_id, summary, output_data,
                evidence, error, recorded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result.task_id, result.investigation_id, result.summary,
                json.dumps(result.output_data, sort_keys=True),
                json.dumps(result.evidence, sort_keys=True),
                result.error, now,
            ),
        )


def get_task_result(connection: sqlite3.Connection, task_id: str) -> dict | None:
    row = connection.execute(
        """
        SELECT task_id, investigation_id, summary, output_data,
               evidence, error, recorded_at
        FROM agent_task_results WHERE task_id = ?
        """,
        (task_id,),
    ).fetchone()
    if row is None:
        return None
    return {
        "task_id": row[0],
        "investigation_id": row[1],
        "summary": row[2],
        "output_data": json.loads(row[3]),
        "evidence": json.loads(row[4]),
        "error": row[5],
        "recorded_at": row[6],
    }


def get_task_dependencies(
    connection: sqlite3.Connection, task_id: str,
) -> list[str]:
    return [
        row[0]
        for row in connection.execute(
            """
            SELECT depends_on_task_id FROM agent_task_dependencies
            WHERE task_id = ? ORDER BY depends_on_task_id
            """,
            (task_id,),
        ).fetchall()
    ]
