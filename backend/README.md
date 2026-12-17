# Sylva Twin backend

FastAPI stores structured orders and stage events. PostgreSQL is used by Compose; the Windows preview uses SQLite. The current estimate is fitted Random Forest operation durations followed by a deterministic SimPy schedule. See [the current forecast and source conditions](../REFERENCE-FORECAST-RU.md).

## Required source layout

Keep the repository together: `app/ml_duration.py` loads `../ml/models/` relative to the backend, and `app/reference_profile.py` loads `../data/reference/`. A backend-only ZIP without those directories cannot produce the current forecast. The Docker build context is the repository root and the Dockerfile is `backend/Dockerfile`.

## PostgreSQL and Docker

From this directory, with Docker Compose 2.20 or newer:

```sh
docker compose up --build -d --wait
```

From the repository root the same command also starts the frontend on port 8080. The backend is exposed at [127.0.0.1:8000](http://127.0.0.1:8000/docs). PostgreSQL stays on the internal network; named volumes retain orders and the active factory configuration separately. The sample database credentials are for the local development stack.

The image includes the fitted models, their attribution and the capacity evidence. It runs as UID 10001; `SYLVA_FACTORY_RESOURCES_FILE=/srv/state/factory-resources.json` points to its writable persisted state directory. A fresh state has unknown factory counts. Explicitly activate the research profile in Swagger or run:

```sh
curl -X POST http://127.0.0.1:8000/factory/profiles/wooden-chair-reference-v1/activate
```

This selects a published **composite wooden-chair scenario**; it does not attest to the resources of an actual factory. Its queue includes only orders confirmed in that profile. The date depends on the stated coating and external holding-space conditions. A wardrobe or kitchen cannot use the 50-chair tunnel capacity.

Compose configuration was validated. A Windows restart was pending on the preparation machine, so image builds and container startup remain unverified.

## Python setup

With Python 3.12 and an application-owned PostgreSQL database, from this directory:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export DATABASE_URL='postgresql+psycopg://furniture:furniture@127.0.0.1:5432/furniture'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The schema is created at startup. Real credentials belong in the environment, never in committed files. The [root guide](../README.md#run-the-showroom-locally) describes the Windows SQLite preview on port 8010.

## Workflow and endpoints

1. Select a documented factory configuration or the named research profile.
2. `POST /orders/estimate` validates product-specific parameters and stores the result. Missing capacity or unsupported profile scope returns an explanation with no calendar date.
3. `POST /orders` confirms an estimated order using `order_id` and `committed_date`; feasibility is rechecked. Confirmation in the research profile is explicitly conditional.
4. Start production with `PATCH /orders/{order_id}/status`; report ordered stage starts/completions through `POST /orders/{order_id}/production`. A direct status change cannot bypass the stage/drying guards.
5. `GET /orders/{order_id}` reads the estimate and stage snapshot. `GET /orders` returns paginated summaries. `PUT /orders/{order_id}` re-estimates an editable order. In-production or completed orders are locked.

`GET /catalog/products` describes the catalog, `/factory/resources` reads inventory/profile data, `/factory/profiles` lists available published profiles, `/factory/status` reads the scoped queue, and `/health` checks the database. Timestamps include zones; the scenario's working calendar is 09:00–17:00 Asia/Almaty on weekdays. Passive package-dry holds continue outside shifts.

Legacy earliest/most_likely/latest fields can contain one identical calculated date; they are null if a supported schedule could not be built. No probability or confidence interval is fabricated. Trained duration predictions are not a validation of the complete order date. Old unsupported saved dates are masked in current responses while their database history is retained.

## Tests

```sh
python -m unittest discover -s tests -v
```

Run `python tests/run_http.py` from this directory to start a separate loopback API, create a disposable SQLite database and apply a test inventory. For PostgreSQL use `python tests/run_http.py --postgres` with an empty test database in `TEST_DATABASE_URL` using the `postgresql+psycopg://` scheme. The HTTP tests write synthetic orders, exercise concurrent confirmations and switch the temporary research profile. The harness shuts down the test server when finished. Use `--benchmark` separately for latency.

The [research runner](../experiments/README.md) compares three forecasts against shared emulator outcomes. The opt-in showroom demo comparison still uses the historical illustration from the initial prototype.
