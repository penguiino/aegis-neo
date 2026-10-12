# Aegis NEO

Aegis NEO is a learning and portfolio project for screening Near-Earth Objects (NEOs). It retrieves asteroid data from NASA's NEO API, validates it with Pydantic, stores close-approach records in SQLite, applies deterministic screening rules, estimates physical quantities, and checks the internal consistency of each assessment.

> **Scientific limitation:** the current kinetic-energy estimate uses an assumed density range and NASA's close-approach relative velocity. It is a screening estimate, not a prediction of impact probability, trajectory, or actual impact energy.

## Current workflow

1. Fetch a NASA NEO feed.
2. Validate incoming asteroid data.
3. Store one row per asteroid and close-approach date in SQLite.
4. Reconstruct asteroids with all stored close approaches.
5. Apply deterministic screening:
   - `ANALYZE` if NASA flags an asteroid as potentially hazardous or as a Sentry object.
   - `ARCHIVE` otherwise.
6. For `ANALYZE` candidates, calculate diameter-derived volume, assumed-density mass, and estimated kinetic energy.
7. Run structural, dependency, and calculation checks.

## Requirements

- Python version specified in `.python-version` (currently Python 3.13)
- [uv](https://docs.astral.sh/uv/)
- A NASA API key for live feed fetching. Automated tests do not require an API key or network access.

## Setup

From the repository root, refresh the lockfile after receiving this cleanup (the development test dependency was added):

```powershell
uv lock
uv sync
```

The scripts read environment variables directly; they do **not** automatically load `.env`. For a PowerShell session, set the key like this:

```powershell
$env:NASA_API_KEY = "your-nasa-api-key"
```

`.env.example` documents the variable name if you want to manage secrets in a local `.env` file using your own environment tooling. Never commit the real key.

Do not commit `.env` or share a ZIP containing real API keys.

## Run automated tests

```powershell
uv run pytest
```

The automated tests use sample data and in-memory SQLite databases. They should not modify your local `aegis.db` or call NASA.

## Manual NASA fetch

Fetch today's feed and print a sample:

```powershell
uv run python scripts/fetch_nasa_feed.py
```

Fetch today's feed and save it to `aegis.db` in the repository root:

```powershell
uv run python scripts/ingest_nasa_feed.py
```

These commands require `NASA_API_KEY` and an internet connection. NASA API rate limits may apply.

## Project layout

- `src/aegis_neo/`: reusable application code.
- `tests/`: automated tests.
- `scripts/`: manual network/database operations.
- `aegis.db`: local runtime database, intentionally not committed.

## Current screening assumptions

- NASA's potentially-hazardous and Sentry flags determine whether an object is analyzed; they are not an impact prediction.
- Density is an explicit assumption supplied to the workflow.
- The workflow currently assesses the earliest close approach stored for an asteroid.
- Distance divided by relative velocity is only a rough ratio; it is not a predicted travel time to Earth or an impact timeline.

## Next planned milestone

Stabilize and test the existing workflow before introducing Jev for bounded decisions. LangGraph, local LLM reasoning, and multi-agent orchestration are intentionally out of scope for this cleanup.
