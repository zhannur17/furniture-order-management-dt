# Catalog workload and forecast checks

The tables below record the earlier experiment. For the current chair workload and equipment model see [Factory assumptions and constraints](18-factory-assumptions.md).

DIP-21, DIP-22, DIP-27 and DIP-28 · Local review · 22 December 2026

## Decisions for the supervisor

The baseline is [GitHub main at 94bc72e](https://github.com/zhannur17/furniture-order-management-dt/tree/94bc72ecdecde7deead8114b7b84b09ac688f05d). The commission sheet and the current tracker use different issue numbers.

| Source | Requirement | Status and proposed boundary |
|---|---|---|
| [Requirements §5](requirements.md) | One cabinet and panel family, six stations | The ten catalog types extend this scope. The existing experiment covers wooden chairs. A chair experiment cannot establish accuracy for cabinets or all ten types. Keep any additional planning examples separate from study results. |
| [FR-04 and verification §4.1](09-verification-plan.md) | Date range and probability, P80 commitment | The manager sees one P80 recommendation. The details panel adds P05, P50, P95 and the share of trials completed by the customer date. |
| [FR-09 and NFR-01](requirements.md) and commission sheet | Stochastic durations and failures, 200 runs per estimate, 10 seconds and an interval within 0.5 day | Each estimate uses 200 trials. Measured timings and a sampling interval appear below. Convergence depends on the order and workload. |
| FR-02, FR-10 and NFR-07 | Material availability, active queue and documented assumptions | The manager-supplied workshop uses illustrative inventory, checks backorders and schedules finite drying racks. The published chair profile assumes materials ready and requires external space after the tunnel. These are distinct conditions. |
| FR-01 and §6 | Configurable orders, quantity 1 to 50 and common dimension limits | Seven tables fit the numerical limits. Product-specific dimension ranges and the 1,000-unit stress example go beyond the common limits. |
| Commission scope | Exclude product design in 3D and live machine connections | The workshop view represents a simulation and manager-reported stages. No machine control or automated 3D product design is introduced. |

## How the system chooses the date

[Forecast trials](../backend/app/forecast_runs.py) use 200 independent random streams indexed from zero with base seed 20261217. Each run starts from the same workload snapshot. Quantity, product specifications and completed stages are fixed. The customer deadline only enters the comparison after scheduling.

The normal scenario follows [the verification plan, section 6.1](09-verification-plan.md). Active operation times follow lognormal distributions with mean equal to the learned duration multiplied by the product workload factor. The coefficient of variation is 15%. The equipment model then applies the assigned device speed. Breakdowns follow a Poisson model with one event per 200 nominal operating hours on average. Each event adds an exponential repair with mean three working hours. The same machine and worker remain occupied through that delay. A confirmed material shortage in the inventory model has a 5% chance of adding one working day to the quoted delivery. The distribution families, reservation during repair and one-day delay are modeling assumptions.

Each trial contributes the latest packing time across the complete order. Sort those times and take ranks 10, 100, 160 and 190 for P05, P50, P80 and P95 respectively. The system replays the selected stream to draw the P80 route. The sample contains exactly 200 observations. Deadline probability is the share completed on or before the requested date. The manager may confirm P80 or a later day after the system rechecks the current queue.

The 95% sampling interval for the P80 date uses order statistics 149 and 172, calculated from the binomial distribution with n = 200 and p = 0.8. Its width is the calendar-day difference between the bounds. Bounds on different days exceed the commission's 0.5-day threshold. A zero-width interval at calendar-day resolution can coexist with variation in completion times. Calibration against observed orders is still required.

## What changes an estimate

The [operation model](../backend/app/ml_duration.py) provides minutes per operation for a source scenario. [Technology rules](../backend/app/technology.py) convert those values to work for one item. SimPy then schedules each unit with the active queue, workers, machines, shifts, coating and final packing. The completion instant is the latest packing finish across all lines. The requested date is a feasibility check. Small changes can move the time within the same day.

The catalog workload version is `catalog-workload-v2`. All the coefficients below are editable engineering assumptions in the technology module. They have no observed order-level calibration. The previous chair workload remains available for reproducing the historical six-scenario experiment and its B2 comparator.

| Product | Inputs used alongside width, height, depth, material, finish and quantity |
|---|---|
| Wardrobe | Doors, shelves, drawers, rail sections, sliding hardware and options |
| Kitchen | Main run, return legs, layout, base, wall and tall modules, overall elevation, drawers, worktop material and hardware |
| Individual kitchen cabinet | Mounting, doors, shelves, drawers and hardware |
| Credenza | Door, drawer and shelf counts and hardware |
| Bookcase | Shelves, columns, back panel and lighting |
| Dining table | Seat-related fit checks, tabletop shape, extra leaf and sliding hardware |
| Chair | Backrest and armrests |
| Desk | Drawer and pedestal counts, cable openings and lighting |
| Bed | Base construction, drawers and headboard |
| Chest of drawers | Drawer count, columns, soft-close hardware and lighting |

The 8.3 m² surface and 12-part reference come from the example wardrobe. A 15% fixed share in the surface factor retains some setup work on small items. The remaining 85% varies with area. The chair reference normalizes the original 450 × 650 × 700 mm example separately. The cutting factors relative to laminated board are 1.05 for MDF and 1.15 for solid wood. Chair cutting is normalized to solid wood. These values are scenario settings. Color is recorded without inventing a changeover time.

For tables the curved top uses an elliptical area. Round and oval edges use cutting and assembly factors of 1.10 and 1.15. The extension adds a quarter of the top area and four proxy components. Seat-related fitting varies by 2.5% per seat around four. The extension applies a 1.2 assembly factor. Further coefficients are visible in the versioned technology module. Replace them with observed component lists, routing sheets, coating specifications and time studies when available.

## Local request check on 22 December 2026

Seven oval extendable tables in solid wood, 2,000 × 700 × 600 mm, four seats, painted with a 24-hour minimum, were submitted at 20:38 Almaty time on 22 December. Two active orders totaling six units preceded the new request. The deadline was 31 December. The reference workshop assumed ready materials and sufficient ambient drying space. Its chair tunnel only processed compatible chairs in the queue.

The API returned **24 December 2026** at P80. Of the 200 runs, 198 finished on the 24th and two on the 25th. Fifteen runs included a breakdown. The P80 route contained 49 operations and finished packing at 12:41 Almaty time. Its peak external holding requirement was eleven units across the queue. Both interval bounds fell on the 24th. The HTTP request through nginx and PostgreSQL took 0.636 s including the response.

A separate local SQLite HTTP benchmark with 200 requests of one to six chairs, 200 trials per request and an empty confirmed queue measured 0.098 s at the 95th percentile and 0.865 s at maximum. The additional request for 1,000 painted chairs took 5.713 s. Reproduce on a temporary database with `python backend/tests/run_http.py --benchmark`. These timings depend on hardware and workload.

## Seven-table rack sensitivity test

The fixture contains seven oval extendable dining tables, each 2,000 × 700 × 600 mm, four seats, painted solid wood, minimum coating hold 24 hours. A read-only replay started on 18 December 2026 at 11:18 in Almaty. It used the [artificial test workshop](../backend/tests/capacity_fixture.py) with one worker and one machine per active stage and no queued jobs.

| Test drying positions | Final packing in Almaty |
|---|---|
| 1 | 25 December 2026, 12:51 |
| 2 | 22 December 2026, 12:51 |
| 7 | 21 December 2026, 09:43 |

Each replay produced 49 events, including seven painting operations, seven separate holds of at least 24 hours and seven packing operations. Production runs on weekdays from 09:00 to 17:00. Passive drying continues overnight and on weekends. The positions are sensitivity cases only. None establishes the available space in a real workshop. The published 50-chair tunnel is inappropriate for extrapolating table capacity.

## Validation

Run these commands with the project Python dependencies installed.

```text
python demo/check_operation_model.py
cd backend
python -m unittest discover -s tests -p test_catalog_workload.py
python -m unittest discover -s tests -p test_p80.py
```

The [grouped check](../demo/check_operation_model.py) trains temporary forests on five folds, keeping each of the 33 sample IDs together. Across 462 out-of-fold observations, operation MAE was 4.5982 minutes for the forest and 4.5045 for the training-group mean. For 396 active-operation observations the corresponding values were 1.2746 and 1.1699. The original single holdout in [metrics.json](../ml/models/metrics.json) is a separate evaluation. Neither evaluation measures actual order-date accuracy. The model file remains unchanged.

The Zenodo [measurement pairs](../ml/data/lead_time_pairs.csv) match the original [processed data](../data/processed/zenodo/lead_time_pairs.csv). The [data quality notes](../data/quality_notes.md) describe missing order-level targets. To test real delivery performance, record the order specification, queue snapshot, available equipment and workers, actual stage times, coating process, release from drying and last packing timestamp on the same production system.
