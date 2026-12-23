# Chair workshop experiments

Use [the current paired protocol and Docker commands](V4.md) for the deployed unit-cycle Random Forest, 200 SimPy schedules per quote and the UPC-based reference emulator. Full-mode evidence is in `evidence-v4-full/`. The pilot in `evidence-v4/` scores a subset of the same cases. The [audit](v4_audit.py) and [test suite](tests/test_v4.py) cover the updated design.

## Historical one-schedule study

The commands below reproduce the earlier stage-duration model and original emulator. Their statistics, synthetic orders and timing results cannot validate the current deployment.

Use a complete checkout with the companion order schema, SimPy scheduler, fitted operation model and reference data. Python 3.12 and `backend/requirements.txt` supply the research dependencies. The standalone [emulator](../emulator/README.md), [audit of source tables](SOURCES.md), generated [DIP-24 splits](../data/synthetic/dip24/) and the tables in [evidence](evidence/) can be reviewed independently. No command needs API credits, a live order database or customer information.

## Run from the repository root

Use a fresh output directory for every run. The runner stops if it would overwrite an earlier study.

```sh
python -m experiments.sources
python -m emulator.validation
python -m unittest discover -s emulator/tests -v
python -m unittest discover -s experiments/tests -v
python -m experiments.runner --quick --output results/smoke
python -m experiments.audit results/smoke
python -m experiments.runner --workers 4 --output results/study
python -m experiments.audit results/study --tables results/verified-tables
python -m experiments.dataset --workers 4 --output results/dip24
```

The quick check uses a shorter warm-up, twelve history orders and two replications of eight evaluated orders per scenario. It leaves the hypothesis decisions empty. The full design produces 36,000 order outcomes and 108,000 paired quotes. The separate dataset command prepares 15,000 synthetic rows with independent streams for future ML work. It leaves the trained weights unchanged.

For the optional research plots run the following in the same environment.

```sh
python -m pip install -r experiments/requirements-figures.txt
python -m experiments.figures results/study --output results/figures
```

## Docker Compose

The optional service runs without a network connection or database volume. It writes only to the host's `results/` directory. Create that directory with write access for the container user (UID 10001) or run the service under the host user on Linux. Use an unused output path if the Python commands have already created these directories.

```sh
docker compose --profile research config --quiet
docker compose --profile research build experiments
docker compose --profile research run --rm experiments python -m experiments.runner --quick --output results/docker-smoke
docker compose --profile research run --rm experiments python -m experiments.audit results/docker-smoke
docker compose --profile research run --rm experiments python -m experiments.runner --output results/docker-study
docker compose --profile research run --rm experiments python -m experiments.dataset --output results/docker-dip24
```

## Read the outputs

| File | Contents |
|---|---|
| `run.json` | Design, seed scheme, RF hash, predicted minutes, reference profile digest |
| `streams.csv` | Order and plant seeds, warm-up counts, scored volume and disturbance counts per stream |
| `inputs.csv` | Accepted synthetic orders and earlier open orders visible at acceptance |
| `history.csv` | Separate B1 history for each scenario |
| `orders.csv` | Actual and predicted working-day leads, dates, signed error and on-time flag per method |
| `order_timing.csv`, `timing.csv` | Raw processing times and per-scenario summaries |
| `replications.csv`, `summary.csv` | Paired replication metrics and scenario means and standard deviations |
| `tests.csv`, `decisions.json` | Paired effects, intervals, raw and adjusted tests, decisions for team review |
| `b1_sensitivity.csv` | B1 results under three preselected buffers |

The [input rules](INPUTS.md), [statistical definitions](METRICS.md), [dataset schema](DATASET.md) and [study results](../docs/14-experiment-results.md) explain the assumptions and results. Re-running the audit checks the generated order streams, all emulator labels and observed backlogs. It verifies B1, checks that B2 is unchanged across paired disturbance settings and recalculates the result tables. A second full run regenerates every prediction. Compare the ten non-timing files for reproducibility on the same software stack. The two timing files vary between executions.
