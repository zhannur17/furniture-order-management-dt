# DIP-24 · Preparing a synthetic order completion dataset

This pipeline produces 15,000 simulated orders for solid wood chairs. Each row describes an order as it arrives and records how many working days the emulator took to pack its final chair. The repository's existing fitted stage-duration model supplies the SimPy comparison. This command prepares data only. It never fits a model, imports a customer database or changes the manager's forecast.

## Reproduction

Use the combined project with Python 3.12 and the dependencies in [backend/requirements.txt](../backend/requirements.txt). Run these commands from the project root, choosing an empty output directory.

```bash
python -m experiments.dataset --output results/dip24 --workers 5
python -m unittest discover -s experiments/tests -p test_dataset.py -v
```

The [design](design.json) supplies the base seed, load fractions and nominal capacity. The dataset uses its own namespace, `DIP-24-chair-streams-v1`. Arrival and factory seeds come from separate SHA-256 derivations for each group. Before simulation the pipeline checks all 240 seeds against one another and against the experiment runner's evaluation and B1 history seeds. A group belongs to a single split. Output order follows the fixed task list even when several processes run in parallel.

Each of the three nominal loads, 70%, 85% and 95%, is crossed with normal and high disturbance. Each of these six scenarios has 20 independent streams. Each stream begins with 20 working days of warm-up. These earlier orders affect workshop conditions but contribute no training rows. The next 125 orders are retained.

| File | Streams per scenario | Streams total | Orders |
|---|---:|---:|---:|
| `train.csv` | 14 | 84 | 10,500 |
| `validation.csv` | 3 | 18 | 2,250 |
| `test.csv` | 3 | 18 | 2,250 |

Use training rows to fit preprocessing and model parameters. Use validation rows for model selection. Keep the test partition separate until evaluation. Never mix the three files and split individual rows again, as neighbouring orders share queues.

## Model table

All three CSV files use UTF-8, comma separators, a header and the same 25 numeric input fields followed by one target. All values are integers except `machine_occupancy` and `oldest_material_wait_hours`, which are decimal numbers. No customer information, stream identifiers, scenario labels or completion timestamps enter the model tables.

| Fields | Definition |
|---|---|
| `weekday`, `shift_second` | Day 0–4, Monday through Friday, and whole seconds since 09:00 local time, 0–28,799. |
| `width_mm`, `height_mm`, `depth_mm` | Width and depth 400–600 mm, height 750–1100 mm, all in 25 mm steps. |
| `quantity` | One to six identical chairs in an order. |
| `armrests`, `slatted`, `painted` | Binary flags. Zero means no armrests, a solid back or raw wood respectively. |
| `hold_hours` | Zero for raw wood. Painted chairs require 24 or 48 hours after tunnel exit. |
| `component_count` | Engineering proxy for total component count, quantity × (8 + 2 × armrests + 4 × slatted). |
| `open_orders`, `open_units` | Earlier orders with outstanding packing, and their total number of unpacked chairs. |
| `ready_queue_units` | Earlier chairs ready for the next stage and awaiting a lane. |
| `in_service_units` | Earlier chairs occupying a production lane, including paused operations and occupied tunnel positions. |
| `holding_units` | Earlier chairs outside the tunnel during the required coating hold. |
| `material_wait_orders`, `material_wait_units` | Earlier orders and chairs still awaiting receipt of materials. |
| `oldest_material_wait_hours` | Elapsed calendar hours since the oldest still-unserved order arrived, zero when none are waiting. |
| `busy_workers`, `available_workers` | Reserved positions and unreserved positions outside setup, across 12 worker positions including the tunnel operator. |
| `busy_machines`, `available_machines` | Reserved devices and unreserved devices outside setup, across 4 cutting machines, 2 nail guns, 3 sprayers and 1 tunnel. |
| `machine_occupancy` | Fraction of the ten devices reserved at that instant. This snapshot includes repair time. |
| `simpy_lead_days` | Optional comparison feature. The existing Random Forest supplies operation durations and SimPy calculates the final packing day at order acceptance. Omit this field when training a standalone predictor for comparison against SimPy. |
| **`lead_workdays`** | **Target.** The inclusive working days from acceptance through final packing in the independent emulator. A same-day completion counts as one. A Friday arrival packed on Monday counts as two. |

Machine and worker counts use distinct equipment and position IDs. A tunnel carrying multiple chairs occupies one machine and one operator until exit. Setup can temporarily leave a position neither busy with an order nor available. Each unpacked chair belongs to exactly one of the ready queue, in service, holding or material waiting categories.

## Audit and validation

`audit.csv` joins to the model tables by `split` and `row_number`, starting at 1 after the header. The remaining audit columns are `scenario`, `stream_id`, `order_id`, `accepted_at`, `packed_at`, `completion_date` and `elapsed_hours`. Timestamps include the Almaty time zone offset. Elapsed hours measure calendar time, including weekends. Keep this file outside model inputs.

`manifest.json` records the exact split sizes, input and target names, benchmark column, seed namespace, 120 stream definitions, reference profile digest, fitted model and emulator parameter hashes and SHA-256 of each CSV. In the initial run, 15,000 orders covered 52,477 chairs and included 11,205 painted orders.

The generator supplies complete records. The application schema normalizes each item before binary encoding and calculation of derived fields. The pipeline checks accepted ranges, finite numeric values, missing or extra fields, queue balances, resource bounds and unique IDs. It verifies one packing endpoint per chair and uses the latest one as the order's completion. Invalid records stop the run. No missing value is imputed and no long lead time is trimmed.

Only preceding orders contribute to the acceptance snapshot. The pipeline uses observed starts, completions, tunnel exits and whether materials have arrived. It never includes future receipt dates, remaining repair times, later orders or the new order's outcome in the inputs. The current order's outcome is joined after its features have been computed. Tests compare prefix-only and complete traces, vary hidden future dates, check tunnel release and verify repeatability.

## Evidence and limits

The [input design](INPUTS.md) documents product choices, offered load and calendar assumptions. [Emulator sources and limitations](../emulator/README.md) trace the base times, crew, setup and quality data to [Zenodo 18778397](https://doi.org/10.5281/zenodo.18778397). The [workshop profile](../data/reference/active-reference-profile.json) combines published machine groups, FPRDI tunnel parameters and UNIDO coating guidance. The [training attribution](../ml/data/ATTRIBUTION.md) describes the existing model inputs. No unrelated dataset rows are treated as observed complete furniture orders.

The emulator and the forecasting model have separate implementations and share some underlying sources. Their agreement cannot establish real-factory accuracy. Generated dimensions vary within catalog limits, but the current geometry multiplier stays at its floor over this range. Armrests, back style, finish, hold and quantity affect the workload. Product mixes, disruption rates and available holding space remain assumptions. Equipment occupancy would require a reliable observation source before a live deployment. The prepared partitions cover one research workshop and do not establish lead times for other furniture lines.
