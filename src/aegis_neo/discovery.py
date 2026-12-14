from dataclasses import dataclass
from sqlite3 import Connection
from uuid import uuid4

from aegis_neo.agents.spotter import SpotterAgent
from aegis_neo.database import (
    create_investigation,
    get_all_asteroid_rows,
    get_investigation,
)
from aegis_neo.database_models import asteroids_from_database_rows
from aegis_neo.ingestion import ingest_feed
from aegis_neo.nasa import get_feed


@dataclass(frozen=True)
class DiscoveryRunSummary:
    asteroids_processed: int = 0
    analyze_count: int = 0
    archive_count: int = 0
    investigations_created: int = 0
    investigations_existing: int = 0


class DiscoveryRunner:
    """Coordinate NASA ingestion, screening, and investigation registration."""

    def __init__(
        self,
        connection: Connection,
        spotter: SpotterAgent | None = None,
    ) -> None:
        self.connection = connection
        self.spotter = spotter or SpotterAgent()

    def run(
        self,
        api_key: str,
        start_date: str,
        end_date: str,
    ) -> DiscoveryRunSummary:
        """Ingest a NASA feed and register newly identified candidates.

        NASA and ingestion exceptions deliberately propagate to the caller.
        """
        feed = get_feed(api_key, start_date, end_date)
        ingest_feed(feed, self.connection)

        rows = get_all_asteroid_rows(self.connection)
        asteroids = asteroids_from_database_rows(rows)

        analyze_count = 0
        archive_count = 0
        investigations_created = 0
        investigations_existing = 0

        for asteroid in asteroids:
            screening = self.spotter.screen(asteroid)

            if screening.decision == "ARCHIVE":
                archive_count += 1
                continue

            if screening.decision != "ANALYZE":
                raise ValueError(
                    f"Unsupported screening decision: {screening.decision}"
                )

            analyze_count += 1

            existing = get_investigation(self.connection, asteroid.id)
            if existing is not None:
                investigations_existing += 1
                continue

            created = create_investigation(
                connection=self.connection,
                investigation_id=str(uuid4()),
                asteroid_id=asteroid.id,
                asteroid_name=asteroid.name,
                screening_decision=screening.decision,
                screening_rule_id=screening.rule_id,
            )

            if created:
                investigations_created += 1
            else:
                # Another process may have inserted the investigation after
                # lookup. SQLite's unique constraint resolves that race.
                investigations_existing += 1

        return DiscoveryRunSummary(
            asteroids_processed=len(asteroids),
            analyze_count=analyze_count,
            archive_count=archive_count,
            investigations_created=investigations_created,
            investigations_existing=investigations_existing,
        )
