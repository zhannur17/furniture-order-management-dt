# Development of an Intelligent Order Management System with Digital Twin Integration for Furniture Manufacturing

Diploma project, Software Engineering

Zhannur Meirambek, Ayazhan Orynbasar, group SE-2412.

## DIP-19 · Initial backend prototype

This snapshot runs the showroom, FastAPI and PostgreSQL independently. It supports
drafts, estimates, order confirmation and status changes. On first startup the
API adds a nullable production record to earlier order tables. Existing orders
keep their original values. Restarting the API preserves the records.

The prototype calculates example dates using synthetic station assumptions.
The fitted operation models, SimPy workshop and experimental evaluation belong
to later tasks. Use this version to test the order workflow only.

Follow the [Docker instructions](#run-the-showroom-locally) below. Run the
[HTTP tests](backend/tests/test_order_api.py) against a separate test database.

## Problem
Customized furniture orders combine many dimensions, materials, components and fittings, so each order is effectively a small engineering task. The delivery date is usually promised in the showroom before anyone has checked factory capacity and material availability. This leads to missed deadlines, rescheduling and expediting.

## Goal
Design and evaluate a system that takes a structured showroom order and, using a simulation-based digital twin of the factory together with material-availability data, returns a delivery-date commitment at order acceptance. Its accuracy is compared with two baseline methods:
- **B1**: average historical lead time plus a fixed buffer (no capacity check)
- **B2**: static capacity check without factory feedback

## Target users
Showroom managers and production planners of small and medium make-to-order furniture manufacturers.

## Expected results
- Prototype: manager web interface, backend API, digital twin
- Factory emulator that provides the "actual" completion dates for evaluation
- Reproducible experiments comparing the twin with B1 and B2 (MAE, on-time share, Wilcoxon test)
- Final article

## Scope
Included: structured digital order, order validation, digital-twin-based delivery-date estimation, minimal manager interface, evaluation on synthetic data.
Not included: pricing, engineering design automation, shop-floor schedule optimisation, deployment in a live factory. The twin is simulation-based and is not connected to physical machines.

## Team
| Member | Responsibility |
|---|---|
| Zhannur Meirambek | Digital twin, statistical evaluation, manager web interface, order schema |
| Ayazhan Orynbasar | Factory emulator, synthetic order generator, baselines B1/B2, experiment runner, backend API and database |
| Both | Requirements, architecture and diagrams, verification plan, final article |

Supervisor: Shyryn Tutkyshbayeva

## Planned technologies
Python, SimPy, FastAPI, PostgreSQL, React/TypeScript, Docker. The final choice is justified in `docs/`.

## Repository structure
- `docs/` research documents, comparisons, requirements, decisions
- `diagrams/` architecture diagrams (sources and exports)
- `backend/` API and database
- `frontend/` manager interface
- `twin/` digital twin
- `emulator/` factory emulator
- `experiments/` evaluation scripts
- `config/` configuration examples (placeholder values only)

## Run the showroom locally

From the repository root, start the showroom interface, FastAPI and PostgreSQL together:

```sh
docker compose up --build -d --wait
```

Open [Sylva Twin](http://127.0.0.1:8080/) to create an order, calculate a delivery estimate and confirm a delivery date. **Orders** lists saved orders and supports production status changes. **Factory status** shows current station workloads. [Swagger](http://127.0.0.1:8080/docs) documents the API.

PostgreSQL stores orders in the Compose volume `furniture-orders_order_data`. Use `docker compose stop` to stop the stack and `docker compose up -d --wait` to resume it. Set `WEB_PORT` or `API_PORT` before startup to change the default local ports (8080 and 8000). The [backend guide](backend/README.md) covers standalone API setup and integration tests.

## Links
- YouTrack: https://furniture-dt.youtrack.cloud/projects/DIP
- Documentation: `docs/`
