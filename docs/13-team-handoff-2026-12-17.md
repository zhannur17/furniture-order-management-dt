# Publication handoff — 17 December 2026

The allocation follows the team's supplied responsibilities. Publishing a file does not imply sole authorship of shared work.

| Publisher | Scope of this handoff |
|---|---|
| Zhannur Meirambek | `frontend/` except its Dockerfile: manager interface, 3D, forecast and stage display; `catalog.py`, `schemas.py`, `technology.py`; `factory_twin.py`, `reference_twin.py`, `reference_profile.py`, `factory_resources.py`, `estimation.py`; related tests; requirements and architecture changes |
| Ayazhan Orynbasar | `main.py`, `db.py`, `errors.py`, `production.py`: API, persistence and stage log; API/database tests; `local_server.py` and launch support; Docker/Compose and dependencies; integration instructions and project management plan |
| Shared ML/research work, included with Zhannur's package | `ml/`, `ml-ui/`, `ml_duration.py`, reference capacity data, source records and verification reports: dependencies of the twin and evaluation materials, without a claim of exclusive authorship |

Digital-twin files currently reside in `backend/app/`. That directory does not change responsibility for SimPy, the domain model or the order schema. `estimation.py` retains legacy demonstration B1/B2 formulas. Ayazhan reviews those lines; both participants should avoid replacing the entire file independently.

## Branches and handoff sequence

1. `ayazhan/backend-release-2026-12-17` contains only Ayazhan's API/database/integration package and shared launch instructions. It is a draft dependency branch and must not be merged into `main` alone as a complete release.
2. Zhannur receives a separate archive, creates `zhannur/twin-ui-2026-12-17` **from Ayazhan's branch**, applies only her package, checks it and commits through her own account. Her branch then contains both dependent parts.
3. Zhannur pushes her branch. The team reviews the complete diff and verification results. The reviewer merges the PR according to project policy; no automatic merge or force push to `main` is performed.

No YouTrack issue number has been invented for this handoff. A `DIP-N` prefix can be added to the PR/commit title after linking an existing issue. These date-based handoff branches preserve separate participant commits.

## Current implementation status

The local manager interface, order API/persistence, fitted RF operation-duration model, deterministic SimPy, drying batches/package-dry hold and 3D scene work together. Sources, selected conditions of the composite research profile and applicability limits are documented in [REFERENCE-FORECAST-RU.md](../REFERENCE-FORECAST-RU.md). Dates are conditional; accuracy on a complete operating-factory history has not been established.

The separate Factory Emulator, Synthetic Order Generator and Experiment Runner remain unimplemented; their directories contain placeholders. B1/B2 are demonstration formulas, not a completed independent experiment. ML holdout metrics are available. Final H1/H2 tests, Wilcoxon/Holm analysis and a research article reporting the final experiments are not claimed complete. These remain tasks for the responsible participants.

Monte Carlo has been removed from the active forecast. Future generated scenarios must not be presented as real training observations. Requirements, architecture, verification, report, article, defense, review, supervisor feedback and YouTrack remain shared responsibilities.

## Git contents

The handoff includes code, small reproducible fitted model artifacts, metrics, permitted processed data and source records. Archives/commits exclude personal order SQLite databases, database backups, logs, process IDs, `.env`, selected local inventory, virtual environments and full research PDFs without redistribution permission. The Three.js license and provenance are retained beside the library.

Docker files include the models, reference data and Three.js, with a separate configuration volume. Container build/run status must be recorded from actual verification rather than inferred from a Dockerfile. The Windows `/ml/` inspector belongs to `local_server.py`; the main container application displays forecasts and model explanations in each order card.
