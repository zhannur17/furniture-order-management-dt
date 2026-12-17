# Review of the supplied Sylva Twin archive

English version; the legacy filename is retained for compatibility.

This is a **historical review of the original Sylva-Twin-Diploma.zip**, before the later implementation described in [README.md](../README.md) and [REFERENCE-FORECAST-RU.md](../REFERENCE-FORECAST-RU.md). Open issues and test counts below describe that review stage, not the current release.

The supplied archive differed from the previously prepared version: it contained no SimPy integration, fitted ML model, model weights, training script or 3D scene. Dates were calculated with Python formulas and repeated random runs.

## Changes made at the initial review stage

1. Removed repeated random runs from the active calculation. Added one deterministic SimPy run with shared station resources, allocated workers and queues.
2. Introduced a weekday calendar, 09:00–17:00, Asia/Almaty. Unfinished work continues in the next shift.
3. Represented drying as a passive process that occupies a separate rack rather than a worker or painting machine. The initial 48-hour paint hold and 24-hour veneer hold were explicit prototype assumptions, not dataset-derived standards. A real workshop requires specifications for its selected coating.
4. Removed probability percentages and three competing dates from the manager interface. For API compatibility, `earliest`, `most_likely` and `latest` held the same planned date, `probability_on_requested_date=null`, `runs=1` and `seed=null`. The response included a detailed timeline and `scheduled_completion`.
5. Marked saved old estimates as legacy rather than presenting them as new calculations.
6. Rechecked current capacity before confirming a date. A date earlier than the current schedule was rejected with HTTP 409; the form also enforced a minimum date.
7. Added checks covering shifts, weekends, passive drying, resource contention, reproducibility without probabilities, legacy estimates, materials and date confirmation.

## Issues identified in the original archive

| Priority | Finding at the time of review | Required response |
|---|---|---|
| High | No fitted completion-date model | Select furniture data and a training target; do not call formulas trained AI |
| High | The database had only a general `in_production` status, without actual stages | Add a stage log with start/completion times and remaining operations |
| High | An order could move directly from `in_production` to `completed` | Introduce stages and completion guards; do not change the lifecycle silently |
| High | All operations of an active order were counted in full | After adding the log, schedule only the remaining work |
| High | Durations, stock, replenishment and B1 values were demonstration inputs | Calibrate against sources and separate evidence from assumptions |
| Medium | An order card showed only a saved estimate | Add a current forecast while retaining the original customer commitment |
| Medium | No 3D scene | Link visual stations to the same IDs and states used by SimPy |
| Medium | Research and defense materials described the earlier method | Review the method and rebuild slides/PDFs after selecting ML and data |

Several of these issues were addressed subsequently. Use the current implementation reports to determine their present status.

## Data reviewed at that stage

- The existing Zenodo, Figshare and Mendeley CSV files were not a single order history. Their rows must not be pooled as observations from one furniture factory.
- Mendeley, *Improvement in the furniture manufacturing*, DOI 10.17632/69wsz4p8n9.1, is CC BY 4.0. The project extract contains process standards/indicators, but insufficient order-arrival and completion history.
- SuXXES, DOI 10.5281/zenodo.17756035, contains stages and timestamps for wooden chairs, but its authors explicitly describe the log as fully simulated. It was not approved as the primary training basis.
- Garment Factory Orders includes dates and a lead-time target, but concerns garment production. It was rejected as the primary source for a furniture model.
- Simulation Input Data, DOI 10.17632/mfw36tn9xy.2, describes 18,782 manufactured products and available labor hours. Furniture specialization and actual order-completion dates were not confirmed, so it was not selected as the primary furniture dataset.
- Papers discussing real furniture orders do not constitute an open dataset without an accessible data file and permission to redistribute it.

At this review stage, no new open dataset had been confirmed that simultaneously supplied real furniture orders, product features, stage history, actual completions and an explicit redistribution license. Training on another industry's data had not begun.

## Proposed research contribution

Develop and experimentally evaluate an updated furniture-order completion forecast that combines a trained remaining-time model, SimPy production constraints and the state of each order. The 3D interface displays that state and the reasons for forecast changes through the same production model.

The presence of ML or 3D alone does not establish scientific novelty. A comparison must use the same test cases for a simple historical method, SimPy alone, ML alone and the hybrid. Relevant metrics include completion-date MAE, bias, missed commitments and response time.

Split training and test data by order and time. Future actual values and final delays must not enter features available to an earlier forecast.

At the initial review, `RandomForestRegressor` was a candidate rather than an integrated model. With actual workshop logs, an appropriate target is hours until actual completion, using only information available at forecast time. Operation-duration tables support an operation-duration model and require their own evaluation.

## Limits of the initial verification

Six tests passed locally and the modified JavaScript/Python syntax was checked. HTTP integration tests requiring PostgreSQL were skipped without `TEST_API_URL`. Docker was not available at that review stage; container builds, migrations and a complete running user journey were not verified then. New ML and 3D work were not claimed complete at that time.

Original PDFs, screenshots, SQL teaching examples and the literature review were retained as historical materials. They may describe the earlier calculation and need rebuilding before use as evidence of current behavior.
