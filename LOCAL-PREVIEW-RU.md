# Sylva Twin local preview

English version; the legacy filename is retained for compatibility. Updated 17 December 2026.

Use [README.md](README.md) for the current launch instructions and [REFERENCE-FORECAST-RU.md](REFERENCE-FORECAST-RU.md) for the active research profile, sources and limits.

## Windows preview

From the repository root, run:

```powershell
powershell -ExecutionPolicy Bypass -File .\START-LOCAL.ps1
```

Open:

- [Manager application](http://127.0.0.1:8010/)
- [API documentation](http://127.0.0.1:8010/api/docs)
- [Historical ML inspector](http://127.0.0.1:8010/ml/)

The server binds to `127.0.0.1`. On a fresh copy, no personal order database or active inventory configuration is supplied. Explicitly activate the documented research workshop through the API as described in README, then refresh the interface.

## Current forecast

The manager receives one calculated completion date. A fitted Random Forest predicts operation durations; SimPy schedules physical items against the selected profile's shared resources, confirmed-order queue, shifts, drying tunnel, package-dry hold and final packing.

The published working configuration is a **composite research workshop for wooden chairs**. Its tunnel accepts up to 50 chairs per batch for a 25-minute cycle. A full package-dry hold follows outside the tunnel: at least 24 hours at 20°C, or the order's explicitly configured longer minimum. One tunnel, a weekday 09:00–17:00 calendar and separate worker pools are selected scenario conditions. External holding capacity is unknown; the forecast reports the required peak occupancy.

This is not a measured inventory of one factory. The chair-tunnel capacity does not apply to kitchens, wardrobes or sofas. Existing legacy orders stay in their own workshop queue; they are not silently moved into the reference profile. End-to-end factory accuracy and an error of five days or less have not been demonstrated.

Product geometry and material effects remain prototype engineering coefficients, not features learned by the operation-duration model. See [ml/README-RU.md](ml/README-RU.md) for training data and holdout results.

## Orders and 3D

Each order card shows its own forecast, production-stage state and WebGL factory scene. Planned activity is distinguished from manager-reported stage events. Calculation results do not create actual production measurements.

Local manager orders and hybrid estimates use `local-orders.sqlite3`. The separate historical ML inspector uses `local-ml.sqlite3` and does not import the manager application's live order queue. Trial forecasts are not appended to actual training labels.

## SQLite and PostgreSQL

SQLite is the default for this single-user local preview. The PostgreSQL adapter remains in `backend/app/db.py`: PostgreSQL uses JSONB and a sequence; SQLite uses JSON and a counter table. A local SQLite run does not verify PostgreSQL concurrency or locking.

To run the API against PostgreSQL, install `psycopg[binary]`, prepare a database and set `DATABASE_URL` before starting, for example:

```text
postgresql+psycopg://USER:PASSWORD@127.0.0.1:5432/furniture
```

The schema is created at startup. Existing SQLite records are not migrated automatically. The historical ML inspector currently accesses SQLite directly; using a single PostgreSQL database for that inspector also requires a storage migration.

Docker Compose serves the manager application with PostgreSQL. The separate `/ml/` inspector is specific to the local Python server. See README for Compose ports, volumes and verification status.

## Quantity and verification

Quantity is scheduled as physical work through shared resources. The requested customer date is a feasibility constraint; it does not increase factory capacity or replace the calculated completion date.

The existing local 1000-chair case, requested for 3 February 2027 and retaining its 48-hour coating floor, produced 1 February 2027 under the selected reference conditions. Its calculated external holding requirement was 69 chairs at peak. This is a requirement of that schedule, not a measured 69-place holding area. The date was not automatically promised to the customer.

Current checks and evidence are recorded in [REFERENCE-FORECAST-RU.md](REFERENCE-FORECAST-RU.md), [REFERENCE-API-VERIFICATION.json](REFERENCE-API-VERIFICATION.json) and [REFERENCE-LIVE-VERIFICATION.json](REFERENCE-LIVE-VERIFICATION.json). They verify program behavior, not physical factory accuracy.

Earlier reports using two single drying places, demonstration racks or an example finishing in 2029 describe superseded configurations. Their dates must not be used as current recommendations or evidence of a real factory's capacity. The standalone inspector also retains historical experimental methods; the main order application is the current reference-profile entry point.
