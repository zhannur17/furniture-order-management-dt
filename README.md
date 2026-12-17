# Sylva Twin — intelligent furniture order management

Diploma project by Zhannur Meirambek and Ayazhan Orynbasar, SE-2412.

The manager interface creates a structured furniture order, displays a completion estimate and a Three.js/WebGL factory twin, and records production stages. The active research pipeline uses a fitted `RandomForestRegressor` for operation durations and one deterministic SimPy schedule for all physical units. No Monte Carlo simulation or API token is required.

The working published reference is a **composite research workshop for wooden chairs**, not an inventory observed at one factory. Its quantities, source links, coating conditions, separate order queue and required external holding space are documented in [REFERENCE-FORECAST-RU.md](REFERENCE-FORECAST-RU.md). Other products are kept in the catalog but do not receive a chair-tunnel forecast. The end-to-end date accuracy is not established.

## Run the showroom locally

Use the complete repository, including `backend/`, `frontend/vendor/`, `ml/models/` and `data/reference/`.

### Windows preview: SQLite, port 8010

With Python 3.12 installed, run from the repository root:

```powershell
.\START-LOCAL.ps1
```

Open [the application](http://127.0.0.1:8010/) and [API documentation](http://127.0.0.1:8010/api/docs). `START-LOCAL.ps1` uses the neighboring development environment if present; otherwise it creates a repository-local `.venv` and installs `requirements-local.txt`.

On a fresh copy there is no saved factory inventory. To select the documented research configuration explicitly, run once and then refresh the page:

```powershell
Invoke-RestMethod -Method Post 'http://127.0.0.1:8010/api/factory/profiles/wooden-chair-reference-v1/activate'
```

Local databases, logs, process IDs and the active factory configuration are runtime files. They are ignored by Git and are not included in handoff archives. Existing orders are not supplied as source fixtures.

### Docker Compose: PostgreSQL, web port 8080

Docker Compose 2.20 or newer is needed for the included backend Compose file. From the repository root:

```sh
docker compose up --build -d --wait
```

Open [the manager interface](http://127.0.0.1:8080/) or [Swagger](http://127.0.0.1:8000/docs). Activate the reference workshop once through `POST /factory/profiles/wooden-chair-reference-v1/activate` in Swagger, or run:

```sh
curl -X POST http://127.0.0.1:8080/api/factory/profiles/wooden-chair-reference-v1/activate
```

Refresh the interface after activation. The archived `/ml/` inspector is specific to `local_server.py` in the Windows preview; Compose serves the manager application, order-level model explanations and WebGL twin, not that separate inspector. PostgreSQL orders persist in `order_data`; factory-profile selection and documented inventory persist separately in `factory_state`. The API runs as a non-root user with a writable state directory. Images contain the fitted models, reference evidence and local Three.js modules; user SQLite files are not copied. `WEB_PORT` and `API_PORT` override the loopback ports. `docker compose stop` keeps both volumes for the next start.

Docker Desktop and WSL were installed during preparation, and Docker Compose configuration validation passed. Windows requires a manual restart to apply the enabled virtualization features; the Docker engine is not ready, so no container build or run is claimed. The Windows preview and Python tests were exercised separately.

## What is implemented

- FastAPI order API, validated product-specific order schema, SQLite preview and retained PostgreSQL adapter.
- Manager interface and one WebGL scene per order, with planned schedules separated from manager-reported events.
- Fitted operation-duration regression, shift-constrained resources, heterogeneous equipment and a finite batch tunnel followed by a separate package-dry hold.
- Source attribution, model evaluation artifacts, and tests for queues, coating holds, batch size, quantity and product scope.

## Reproduce the study

The [experiment guide](experiments/README.md) covers the independent factory emulator, generated orders, the historical and static baselines, statistical analysis and the separate [DIP-24 dataset](experiments/DATASET.md). The complete checkout requires the twin and model files from the companion handoff. See [integration order](docs/13-team-handoff-2026-12-17.md).

```sh
python -m experiments.runner --quick --output results/smoke
python -m experiments.audit results/smoke
```

The [study report](docs/14-experiment-results.md) gives both successful and unsuccessful comparisons. Its simulated outcomes are separate from showroom orders and model training. The research baselines live in `experiments/baselines.py`. The optional legacy demo comparison in the showroom has a different purpose and supplies no evidence for the study.

## Verification

Install the appropriate dependency file before running tests. From `backend/`:

```sh
python -m unittest discover -s tests -v
```

The external HTTP suite is skipped unless `TEST_API_URL` targets a disposable test database; do not point it at personal orders. From the repository root, the standalone historical ML experiment has its own tests:

```sh
python -m unittest discover -s ml/tests -v
```

From the repository root, `python backend/tests/run_http.py` runs the external HTTP suite on a temporary SQLite database. For an empty disposable PostgreSQL database, set `TEST_DATABASE_URL` and add `--postgres`. Run `python backend/tests/run_http.py --benchmark` to measure the latency of 200 separate requests plus a 1,000-chair stress request. See the [verification plan](docs/09-verification-plan.md) for test scope and limitations.

## Data, models and licenses

- [Data source register](data/sources.md), [training attribution](ml/data/ATTRIBUTION.md), and [capacity evidence](data/reference/) keep sources separate.
- Zenodo measurements are CC BY 4.0; the selected order-path source is reported as CC0 by its publisher. The new capacity profile is not a new set of observed order labels.
- PIDS is linked for a small factual parameter extraction; its full copyrighted PDF is not redistributed. UNIDO permits credited quotation/reprint as recorded in the evidence JSON.
- `frontend/vendor/three/` includes the MIT license and provenance. The roughly 0.8 MB of fitted `.joblib` artifacts are versioned with their metrics, source data and training script. Only load model artifacts supplied by a trusted project source.
- The furniture-photo dataset was researched and documented, but no curated photo subset or image model is claimed to be implemented.

## Team and project

Zhannur: digital twin, SimPy, frontend, manager interface, order schema and statistical evaluation. Ayazhan: backend, database, factory emulator/generator, baselines, experiment runner and Docker. Requirements, architecture, verification, reporting and defense work are shared. The push handoff records concrete file ownership; planned responsibilities do not imply those components are complete.

YouTrack: https://furniture-dt.youtrack.cloud/projects/DIP
