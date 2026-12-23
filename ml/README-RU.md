# Fitted furniture-production models and SimPy

For the 23 December reference workshop use [the measured training data](data/ATTRIBUTION.md), [fresh refit verification](verify_refit.py) and [combined system evaluation](../docs/19-commission-checks.md). The two active artifacts are `unit_cycle_rf.joblib` and `equipment_rf.joblib`. The following 17 December notes refer to the earlier models.

## Historical application integration

The fitted operation-duration model is integrated into the main Sylva Twin application. The manager's completion date comes from one pipeline: learned operation durations followed by the digital twin's resource-constrained schedule.

The working **composite wooden-chair research profile** is documented in [REFERENCE-FORECAST-RU.md](../REFERENCE-FORECAST-RU.md). Launch instructions are in [README.md](../README.md). That profile uses a finite batch tunnel followed by a separate package-dry hold. It does not use the historical standalone experiment's rule `max(ML, SimPy)` or its individual drying-place configuration.

Two fitted model files and their evaluation metrics are retained. They were not retrained on simulation output. The second model, trained on 24 complete production paths, **does not determine the manager's current date**. The separate `/ml/` inspector exposes historical experiments and model metrics; use the main order application for the current reference-profile calculation.

**Neither model outperformed its simple baseline overall in the reported holdout evaluation. This is not a validated completion-date model for every furniture order.**

## Training data and models

### Seven operation durations: existing project measurements

`models/stage_duration_rf.joblib` estimates cutting, assembly, puttying, sanding, painting, drying and packing durations.

The source is `data/lead_time_pairs.csv`: 231 before/after measurement pairs, 33 pairs for each of seven operations. Reshaping produces 462 observations without adding invented orders. Features are operation and the production scenario `before`/`after`. Before/after denotes process-improvement scenarios, not successive states of one order. Measurement number was not used as a feature.

During evaluation, both sides of a `sample_id` pair were kept in the same split. This conservative grouping does not claim that the same sample number across different operations identifies one order. The split contained 336 training observations and 126 test observations. The delivered artifact was then refitted on all 462 observations.

Test mean absolute error:

| Evaluation | Random Forest | Operation/scenario mean baseline |
|---|---:|---:|
| Overall | 5.319 minutes | 5.200 minutes |
| Drying | 30.230 minutes | 30.099 minutes |

The source table has no dimensions, material, coating type or layer count, so the model has not learned their effects. The reported target is stage time in minutes per unit; isolated machine-processing time is not separately confirmed.

In the current reference profile, published tunnel and coating constraints govern drying/package readiness. The new capacity evidence is a SimPy configuration source, not additional training labels.

### Observed full production-item lead time: a separate furniture log

`models/order_leadtime_rf.joblib` predicts calendar days from the first carpentry posting to the last packing posting. Every selected path includes painting. This is an identified production item/batch, not a confirmed completion date for a multi-item customer order.

Of 27 candidate paths in `data/order_paths.csv`, three internal `MAN` records were excluded. **24 paths remain, with real-world provenance as stated by the original log publisher.** Missing completions were not invented and ambiguous production identifiers were not merged. Drying is not labeled separately. The overall interval can contain drying and other waits, but those components cannot be isolated from the timestamps.

Features are item name, original `Quantity`, month and weekday of the first event. For this small selected sample, quantity is stable across events within each path. Its physical unit is unconfirmed, so it is named `quantity_source_units` and is not automatically equated to the scheduler's `units`. Order ID, final event count, packing date and the Painting→Packing interval are excluded from input features.

Temporal evaluation used 1 June 2023 as the boundary:

- 13 orders completed before the boundary for training.
- Seven orders started on or after the boundary for testing.
- Four paths crossing the boundary were excluded from evaluation.
- No `Sales order` identifier appears in both training and test.

**MAE is 25.775 calendar days**, compared with 25.286 days for the training-lead-time median. Seven test orders, including three item names absent from training, do not support a claim of reliable generalization. Parameters were not tuned against the test set.

After evaluation, the experimental working artifact was fitted on all 24 paths. `order_leadtime_rf_evaluation.joblib` retains the evaluation model.

Both Random Forests use 200 trees, maximum depth 6, a minimum of two observations per leaf and `random_state=42`. Randomness in Random Forest training does not imply Monte Carlo factory simulation or repeated scheduling runs.

## Historical standalone experiment

The following describes `forecast.py` and its archived examples, **not the current reference-profile date calculation in the main application**.

`forecast.py` loads the saved models, obtains learned stage durations and performs **one** SimPy run. Every physical item follows the complete route, including painting, drying and packing; order completion is not assembly completion alone.

- Active work runs Monday–Friday, 09:00–17:00, Asia/Almaty. Work pauses at shift end, retaining the machine until it resumes.
- Each active station place has its own worker. Station and drying-place counts are explicit configuration inputs, not observed factory staffing.
- Passive drying continues overnight and over weekends. It occupies a drying place but no worker.
- Painted products require an explicitly positive minimum coating hold. The experiment uses the greater of the predicted drying-stage duration and that minimum.
- The example's **48-hour hold is a demonstration engineering assumption**, not a learned result or universal standard. It must be replaced with the selected coating's verified specification. Short measurements from another factory cannot establish that this workshop's furniture dries within a few hours.
- The historical result uses the later of the SimPy schedule date and experimental per-item ML dates. This is a selected reconciliation rule, not a hybrid trained and validated on actual complete orders.

The sources concern different production conditions; the experimental JSON states that they are combined. Stage time approximates service time even though source measurements may include waiting, so adding queues can count some delay twice. **End-to-end date accuracy was not measured** because no consistent history links these same orders to resources, shifts and confirmed coating readiness.

Items must occur in the artifact's `supported_items`. An unfamiliar wardrobe, material, coating or dimension is not automatically a learned example. This historical target forecast accepts only painted routes. Partial-state support is limited to a fully completed prefix of stages; unfinished work within a stage is not represented. The standalone experiment does not import the main application's live factory portfolio.

## Running the historical ML package

Use Python 3.12 and this directory's `requirements.txt`. From `ml/`:

```powershell
python -m pip install -r requirements.txt
python train.py
python forecast.py --input example-order.json --output example-forecast.json
python -m unittest discover -s tests -v
```

Training has already been completed; `train.py` need not be rerun to use the supplied artifacts. Training is short because the tables are small. It is not neural-network training on millions of orders.

`models/metrics.json` contains the evaluation results and SHA-256 hashes of input tables. Nearby CSV files record split membership, test predictions and baseline comparisons. `example-forecast.json` records the historical date, both model components, resource configuration and every item's route.

The original checks cover every item completing every stage, operation order and the minimum hold; eight-hour shifts and resource capacity; weekend drying followed by packing during a shift; rejection of unsupported products or missing coating holds; and repeatability. Later checks extend the package. These verify software behavior rather than accuracy in an operating factory.

## Sources and publication

- Operation measurements: [Zenodo 18778397](https://zenodo.org/records/18778397), related [Cabrejo Velazco et al. paper](https://www.tandfonline.com/doi/full/10.1080/23311916.2026.2698337), **CC BY 4.0**. The table comes from the previously prepared project data. Original files and detailed attribution are recorded in the earlier project source package. Transformations here reshape paired measurements into a long table and fit regression models.
- Order paths: Abdelrahman Elsaraf, [Production timing](https://www.kaggle.com/datasets/engamohammed/production-timing), version 14, **CC0: Public Domain according to publisher metadata**. Unambiguous paths were extracted locally from `data actual time work 2023.csv`; internal MAN records were excluded. Raw files, metadata and extraction code are in the earlier dataset-search package.
- Current capacity/coating sources are separately attributed in [REFERENCE-FORECAST-RU.md](../REFERENCE-FORECAST-RU.md). They are not a new observed-order dataset and have not been merged into these training labels.

A credible forecast across the full catalog still requires more real completion labels, catalog coverage, resource history and verified coating technology, followed by another temporal evaluation. Synthetic completion dates have not been used to fill that evidence gap.
