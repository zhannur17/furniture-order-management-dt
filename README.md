# Sylva Twin — intelligent furniture order management

Diploma project by Zhannur Meirambek and Ayazhan Orynbasar, SE-2412.

## Advisor demonstration

These instructions apply to the integrated checkout with both contributors' branches. See the [review order](docs/21-team-handoff.md). The DIP-19 branch runs the earlier standalone prototype. For the full demonstration, verify that `backend/app/forecast_runs.py`, `ml/models/unit_cycle_rf.joblib`, `frontend/workshop-3d.js` and `defense/evidence.js` are present.

See [catalog workload and forecast checks](docs/17-catalog-planning.md) for product parameters, the seven-table drying tests, model validation and open scope decisions.

See [factory assumptions and the 100-chair check](docs/18-factory-assumptions.md) for the current chair model, source cells, holiday coverage, staffing sensitivity and [replay results](docs/workshop-replay.json). The current model learns per-unit processing time. Real full-order accuracy still needs labelled packing records.

Start Docker Desktop and double-click [START-ADVISOR.cmd](START-ADVISOR.cmd) on Windows. The [manager](http://127.0.0.1:8090/#orders), [study results](http://127.0.0.1:8090/defense/) and [API](http://127.0.0.1:8091/docs) use a separate Compose project. The first run creates three demonstration orders through the API in an empty database. Later runs keep existing records. Read the [demonstration and requirements checklist](docs/16-advisor-review.md) for the presentation order, evidence, and outstanding work.

The manager sees one **P80 completion date**. A fitted `RandomForestRegressor` supplies operation times. SimPy schedules the current queue and all units in 200 trials with variable durations and machine disruptions. The 160th final packing time in ascending order supplies the recommended date and the 3D workshop preview. The details panel includes the requested-date probability and the P05, P50 and P95 dates. The forecast runs locally.

The research workshop supports exactly ten catalog products. Enter supplier availability per line when materials are pending. Missing dates assume available stock. Sufficient ambient holding space is assumed. Painted solid-wood chairs use a batch tunnel and a separate hold. Other coated items use an ambient hold per unit. See [factory assumptions](docs/18-factory-assumptions.md). Recalculate a saved estimate before confirmation when assumptions change.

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

Refresh the interface after activation. [Model research](http://127.0.0.1:8080/ml/) shows read-only evaluations from `ml/models/metrics.json` and `ml/models/equipment_metrics.json`. The experimental scenario archive remains specific to the Windows preview. The order form uses the deployed models and the SimPy schedule.

PostgreSQL orders persist in `order_data`. The selected workshop and documented inventory persist in `factory_state`. The API runs as a non-root user. No SQLite orders are imported. The default credentials and loopback ports are intended for local development. Set `WEB_PORT` and `API_PORT` to change the ports. Use `docker compose stop` to keep both volumes for the next start.

The [Docker verification](docs/15-docker-verification.md) covers a clean build, an order for 1,000 painted chairs, persistence across container recreation, seven HTTP checks and a complete run of the six research scenarios. The checks used the combined source with the companion changes applied.

## What is implemented

- FastAPI order API, validated product-specific order schema, SQLite preview and retained PostgreSQL adapter.
- Manager interface and one WebGL scene per order, with planned schedules separated from manager-reported events.
- Fitted operation-duration regression, shift-constrained resources, heterogeneous equipment and a finite batch tunnel followed by a separate package-dry hold.
- Source attribution, model evaluation artifacts, and tests for queues, coating holds, batch size, quantity and product scope.

## Reproduce the study

The [paired study](experiments/V4.md) runs a separate chair emulator, B1, B2 and the current forecast. [Calibration](experiments/CALIBRATION.md) is evaluated offline. The archived synthetic data under data/synthetic/dip24 are excluded from RF fitting.

```sh
python -m experiments.runner --quick --output results/smoke
python -m experiments.audit results/smoke
```

Use the [current evidence checklist](docs/19-commission-checks.md), [article draft](docs/20-article-draft.md) and [team handoff](docs/21-team-handoff.md). The [earlier study](docs/14-experiment-results.md) used a different model. Keep its results separate.

## Verification

Install the appropriate dependency file before running tests. From `backend/`:

```sh
python -m unittest discover -s tests -v
```

The external HTTP suite is skipped unless `TEST_API_URL` targets a disposable test database; do not point it at personal orders. From the repository root, the standalone historical ML experiment has its own tests:

```sh
python -m unittest discover -s ml/tests -v
```

From the repository root, `python backend/tests/run_http.py` runs the external HTTP suite on a temporary SQLite database. For an empty disposable PostgreSQL database, set `TEST_DATABASE_URL` and add `--postgres`. Run `python backend/tests/run_http.py --benchmark` to measure the latency of 200 requests of 200 SimPy trials each plus a 1,000-chair stress request. See the [verification plan](docs/09-verification-plan.md) for test scope and limitations.

## Data, models and licenses

- [Data source register](data/sources.md), [training attribution](ml/data/ATTRIBUTION.md), and [capacity evidence](data/reference/) keep sources separate.
- Zenodo measurements are CC BY 4.0. The selected order-path source is reported as CC0 by its publisher. The [UPC chair parameters](emulator/UPC.md) retain their attribution and CC BY-NC-SA 4.0 terms.
- PIDS is linked for a small factual parameter extraction; its full copyrighted PDF is not redistributed. UNIDO permits credited quotation/reprint as recorded in the evidence JSON.
- `frontend/vendor/three/` includes the MIT license and provenance. The roughly 0.8 MB of fitted `.joblib` artifacts are versioned with their metrics, source data and training script. Only load model artifacts supplied by a trusted project source.
- Each category includes a credited [photo source](frontend/catalog-photos.json). The site opens its source page only on request. Images are not inputs to the forecast.

## Team and project

Zhannur: digital twin, SimPy, frontend, manager interface, order schema and statistical evaluation. Ayazhan: backend, database, factory emulator/generator, baselines, experiment runner and Docker. Requirements, architecture, verification, reporting and defense work are shared. The push handoff records concrete file ownership; planned responsibilities do not imply those components are complete.

YouTrack: https://furniture-dt.youtrack.cloud/projects/DIP
