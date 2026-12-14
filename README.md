# Aegis NEO

### Near-Earth Object Threat Assessment Swarm

**An open-source multi-agent system for discovering, investigating, and assessing Near-Earth Objects through scientific computing and collaborative AI agents.**

Aegis NEO aims to transform publicly available astronomical data into structured, evidence-based asteroid assessments.

By combining deterministic scientific analysis with specialized AI agents, the project is designed to identify objects warranting further investigation, verify scientific findings, research relevant literature, and generate technical assessment reports.

## What is Aegis NEO?

Monitoring Near-Earth Objects involves more than collecting astronomical observations. Meaningful assessment requires processing data, evaluating physical characteristics, examining orbital information, validating calculations, and consulting scientific research.

Aegis NEO approaches this challenge through a coordinated team of specialized agents, each responsible for a distinct part of the investigation process.

## The Agent Swarm

| Agent | Responsibility |
|---|---|
| **Spotter** | Discovers and screens Near-Earth Objects to identify candidates for investigation. |
| **Physicist** | Performs scientific analysis and physical calculations. |
| **Checker** | Independently verifies calculations, assumptions, and findings. |
| **Researcher** | Investigates relevant scientific literature and research publications. |
| **Orchestrator** | Coordinates agents and manages investigation workflows. |

## Scientific Approach

Scientific reliability is a fundamental design principle.

Aegis NEO aims to distinguish between preliminary screening alerts and scientifically established impact risks.

- Deterministic calculations for reproducible scientific results.
- Explicit assumptions and traceable evidence.
- Independent verification of critical findings.
- Public astronomical data from authoritative sources.
- Clear distinction between estimated physical properties and established orbital-risk information.

A close approach does not imply an impact, and screening results are not presented as impact probabilities.

## Technology

Built primarily with Python and open-source scientific tools.

- **Python** — Core application and agent infrastructure.
- **Pydantic** — Data validation and structured contracts.
- **SQLite** — Persistent data storage.
- **Astropy & SciPy** — Scientific computation.
- **pytest** — Automated testing.
- **NASA/JPL APIs** — Astronomical data sources.

The project prioritizes free public data and open-source technologies.

## Project Status

<badge color="success">Active development</badge>

Aegis NEO is under active development. Its foundational data pipeline, scientific calculations, assessment functionality, agent contracts, Spotter, orchestration infrastructure, and persistent investigation registry are implemented.

The multi-agent investigation workflow is being developed incrementally.