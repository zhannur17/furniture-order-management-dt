# Digital twin — factory assumptions and constraints

The current research profile uses the baseline per-unit cycles, a machine-specific adjustment and a local shift calendar. The manager can inspect the assumptions and review measured forecast errors separately from the historical experiment.

## What the forecast covers

The reference workshop estimates the time from the selected factory snapshot to final packing. Optional material availability dates delay release of the whole order until all reported materials are present. Blank dates assume available stock. It includes the existing confirmed queue, shifts, machine and worker availability, simulated repairs, drying and holding. It excludes estimation of supplier lead times, customer approvals, shipping, installation and unscheduled closures. An inquiry-to-delivery date requires separate evidence for those steps.

The manager sees one P80 date. The model sorts the final packing times of 200 SimPy runs and selects rank 160. This is a percentile under the specified assumptions. Actual coverage on unseen full orders has yet to be measured. A requested date is a comparison target and never changes the sampled workload.

## Resource assumptions

The [Zenodo workbook](https://doi.org/10.5281/zenodo.18778397) reports operator positions in `Figure_Data`, row 27. The equipment groups come from `Simulation_Input_Data` and the study diagram. A free machine needs a free worker. The model assumes dedicated crews, which permits different stages to run at the same time on different chairs.

| Stage | Source position count and cell | Model positions | Equipment or constraint |
|---|---|---:|---|
| Cutting | 2, C27 | 2 | Four cutting devices, up to two jobs together |
| Assembly | 2, G27 | 2 | Two nail guns |
| Puttying | 2, K27 | 2 | Worker capacity only, bench count unknown |
| Sanding | 2, O27 | 2 | Worker capacity only, machine count unknown |
| Painting | 2, S27 | 2 | Three spray guns, up to two jobs together |
| Drying | 0, W27 | 1 | One shared tunnel in the chair scenario, using a separate source |
| Packing | 1, AA27 | 1 | Worker capacity only, bench count unknown |

The workbook sums to 11 positions. The reference model adds one tunnel operator from [PIDS/FPRDI, printed page 50](https://pidswebs.pids.gov.ph/CDN/PUBLICATIONS/pidsrp0207.pdf#page=67). The resulting 12 positions are an assumed staffing plan. No source establishes that these exact resources, staff and process rules coexist in one factory.

- The calendar uses Monday to Friday, 09:00–17:00 in Almaty. Staffed activities stop on weekends, listed holidays, and during the 13:00–13:50 break. The ten-hour source shift has 50 minutes of breaks in C11. We transferred the allowance to the project's eight-hour shift. Its placement is a planning assumption. Opening setup takes 50 minutes at cutting, five each at assembly and sanding, seven at painting and zero elsewhere (Figure_Data row 24). Setup applies once per working day. One cutting position has 380 productive minutes per full day. The two positions together provide 760 minutes.
- The [official calendar](https://www.gov.kz/article/33969?lang=ru), [New Year notice](https://www.gov.kz/org/almaty-bala/press/news/details/1352835?lang=ru) and [holidays law](https://old.adilet.zan.kz/kaz/docs/Z010000267_/compare) inform the [offline list](../backend/app/work_calendar.py). The list covers 2026 and fixed holidays and statutory transfers in 2027. The provisional date of Qurban Ait in 2027 is excluded. Exceptional swaps, leave and shutdowns are unknown. Outside this range only weekends close the workshop.
- The reference profile assumes material is ready. Active work counts only unfinished stages. Progress within a partially finished stage is unknown. The calendar may be optimistic when previous orders, setup changes or supply delays are missing.
- Painted solid-wood chairs are treated as compatible with the selected cellulose lacquer. One shared tunnel processes up to 50 chairs per cycle, using the lower end of a published 50–55 range and a mean of 25 minutes. It dispatches available chairs without waiting for a full batch. Separate loading and unloading times are unknown.
- Following the tunnel, holding continues through nights and weekends. The model applies the longer of the requested minimum and 24 hours at 20 °C from the [UNIDO package-dry guide, printed page 213](https://downloads.unido.org/ot/48/20/4820340/15001-20000_17525.pdf#page=211). Actual coating specifications must be checked. Available holding space is unverified. The model reports the required peak through packing. Other coated products use ambient holds.
- Each active stage uses a lognormal service time with the measured baseline coefficient of variation. A sensitivity run uses 15% instead, as specified in the [original experimental design](09-verification-plan.md). The design supplies one failure per 200 nominal machine hours on average and a mean repair duration of three working hours. These are experiment settings and have no observed breakdown labels here.

## One primary training source

Both live Random Forest regressors use the same furniture study. The [attribution and extraction notes](../ml/data/ATTRIBUTION.md) identify the source and transformations.

| Workbook sheet | Records and use | Limits |
|---|---|---|
| Lead_Time_Paired Data | The current workshop uses 33 baseline samples for each of seven operations, 231 observations from B21:AH27. | The model knows the operation only. Product and order identifiers are missing. The older 462-observation model is separate. |
| Simulation_Input_Data | 38 timings for each of nine machines, 342 observations. The second model uses operation and device for cutting, assembly and painting of eligible wooden chairs. | Mixed products. Only relative device speed is used. Row 15 is a setup record with unknown trigger frequency. |
| Figure_Data | Operator positions by stage | Model configuration only |

The two technical publications supply drying parameters. IKEA, other image datasets, Kaggle order paths and supplier price lists do not train the deployed forecasts. Historic experiments remain available separately. No simulated completion dates are used as training labels.

The [published study](https://doi.org/10.1080/23311916.2026.2698337) distinguishes current-state cycle times and waiting between operations. On the map the rounded cycles sum to 413 minutes and waiting adds 38 minutes. SimPy schedules the queue directly. Adding the 38 minutes or the 451-minute total again would double-count time. The 240-minute general drying cycle is superseded by the tunnel and package-dry policy for eligible chairs.

The baseline Random Forest predicts an entire operation. Its nominal minutes are multiplied by an explicit workload factor. For eligible chairs, the assigned device adjusts that value by its predicted service time divided by the mean of device predictions at the same stage. This is a transfer assumption. A single machine visit does not establish full cutting time. Repairs are added once without a machine speed multiplier. Queue and shift waiting accrue separately.

One reference chair has a surface multiplier of one. The former 0.25 discount was removed. Quantity determines job count. Geometry, materials and component counts are engineering rules. For the 100-chair example the cutting multiplier is 0.91182. The cycle forest returns 84.86 minutes before adjustment and about 77.38 nominal minutes for those dimensions, before device assignment. At 760 combined productive minutes per day this implies about 10.2 full cutting shifts for 100 chairs, before dispatch, queue and disruptions.

### Held-out performance

| Model | Training, test, final refit | RF MAE (min) | Mean MAE (min) |
|---|---|---:|---:|
| Per-unit operation | 175, 56, 231 | 2.994 | 2.992 |
| Machine service | 270, 72, 342 | 2.121 | 2.119 |

For each model, the final eight measurement columns are held out together across stages or machines. The source supplies no chronological order IDs for this split. Both forests are close to their respective training means and slightly worse in aggregate. The models have categorical inputs and cannot learn order-specific delays from these data. These errors describe minutes per operation only. The deployed application has no verified end-to-end error in days.

## Evaluation — 100 identical painted chairs

Replay from 23 December 2026 at 15:54 Almaty, with six units across two prior orders. The chairs measure 500 × 800 × 350 mm (width × height × depth), with solid wood, arms, solid back and a 24-hour hold after the tunnel. The customer deadline does not select the result.

| Scenario | P80 final packing | Calendar date difference |
|---|---|---:|
| Archived chair workload with size discount, two painters | 30 Dec 2026 | 7 days |
| Earlier device-only calculation before full-cycle correction | 31 Dec 2026 | 8 days |
| Current full-stage model, two orders in progress | 13 Jan 2027 | 21 days |
| Current model with an empty queue | 13 Jan 2027 | 21 days |
| Sensitivity with only one cutter | 28 Jan 2027 | 36 days |
| Sensitivity with only one painter | 13 Jan 2027 | 21 days |
| Original verification plan variation of 15% | 13 Jan 2027 | 21 days |

In the selected P80 schedule, cutting takes 131.97 combined resource hours and painting takes 40.56 hours. The last chair leaves the tunnel on 12 January, completes its 24-hour hold on 13 January and finishes packing at 15:21 Almaty. Peak holding demand including the queue is 15 units. Of the 200 simulated final packing dates, 189 fall on 13 January and 11 on 14 January. The 95% sampling bounds for P80 both fall on 13 January. That interval says nothing about uncertainty in the factory assumptions.

The input queue includes four coated chairs already past cutting, assembly and puttying, and two unfinished chairs without paint. In the independent empty-queue replay the selected packing time was 14:24 on the same date. The bottleneck here is cutting. Two painters were important in the archived equipment-only version. In the updated replay changing the number of painters to one left the P80 date unchanged.

Seven painted extendable oval tables (2000 × 700 × 600 mm) starting 22 December at 20:38 finished on 24 December in the P80 replay, with a 24-hour ambient hold per table. These are catalog extrapolations without table-specific calibration. The 1,000-chair stress example finished on 3 June 2027, conditional on the published calendar coverage. These workloads and dates are [reproducible schedules](workshop-replay.json).

[Manufacturer MUKU Home](https://muku-home.com/restaurant-armchairs/) describes roughly 25 days for regular production after drawings and sample approval. [Olleo](https://www.olleofurniture.com/faq/) quotes 45 days for an initial order after deposit and final approvals. Both sites describe a minimum of 100 units per model. They do not provide matched observations for this design, routing, crew or queue. They supply context only and impose no artificial minimum on a forecast.

### Sensitivity to inaccurate process times

Each test changes active cycle times together. It holds the queue, roster, coating constraints, calendar and seed schedule fixed. Each cell represents a separate set of 200 runs. These multipliers test robustness only. No multiplier from this table enters the manager forecast.

| Error in active cycle minutes | −30% | −20% | −10% | 0% | +10% | +20% | +30% |
|---|---:|---:|---:|---:|---:|---:|---:|
| P80 in January 2027 | 8 | 11 | 12 | 13 | 14 | 15 | 18 |

The ten-day spread indicates why high agreement among the 200 runs cannot substitute for empirical date calibration. The drying-cycle MAE alone is 18.41 min in the general held-out test. Across the six active stages the forest and the stage mean both score about 0.425 min. This excludes the externally specified tunnel and package-dry policy, device and construction adjustments, and all order-level waiting.

### Independent check and remaining evidence gap

[Ramos Jaime, USAT, Appendix 2, pp. 29–30](https://repositorio.usat.edu.pe/server/api/core/bitstreams/60fde69e-7749-4eb4-b9d2-754006de7136/content#page=29) reports chair operation samples. Twelve cutting observations average 21.13 minutes and twelve assembly observations average 28.90 minutes. The updated example uses 77.38 and 29.00 nominal minutes respectively before device assignment. The cutting discrepancy is important. Different machinery, construction and task definitions prevent pooling the observations or treating them as date validation. Varnishing is not interchangeable with this model's spray operation.

The [UPC wooden-chair case](https://repositorioacademico.upc.edu.pe/server/api/core/bitstreams/ec5b2a51-9c35-591e-8a3a-604455dc82e6/content#page=190) reports approximately 14 days before improvements and computes about 11 working days after improvements for 100 chairs. The calculation is based on monthly throughput. The order list and chair demand table use no reliable common order identifier. [CV Sekar Langgeng](https://repository.unissula.ac.id/28080/1/Teknik%20Industri_31601800086_fullpdf.pdf#page=62) includes a plan for 170 chairs and station measurements. The study does not establish release and final packing times for that chair order. Neither source enters training.

The [screening report](../ml/models/source_audit.json) covers both [Production timing](https://www.kaggle.com/datasets/engamohammed/production-timing) exports. Of 11,033 and 33,989 rows, respectively, 24 and five production lines passed ID, posting sequence and quantity checks. Zero sales orders passed for all observed lines. The ten chair paths ranged from one to 14 units and all involved upholstery. The [three-product scheduling dataset](https://doi.org/10.5281/zenodo.24267310) includes 100 units of product J2 completed at working day 36.98 from a shared planning origin. Its product type and individual start are unknown. No supplier terms, posting dates, observations matched by calendar date alone or generated schedules serve as order labels.

Factory status now compares the original saved P80 to manually reported packing completion in local calendar days. It separates earlier forecasts from the current version and shows MAE, signed bias and the share finished by P80. Demonstration entries may appear. No automatic retraining uses these events. To evaluate customer promises, collect matched order IDs, quantities, design and coating data, material readiness, actual rosters, backlog at quote time, start and final packing timestamps. Freeze each forecast at quote time. Compare against later completed orders using calendar-day MAE, the share completed by P80 and the same baselines on identical orders. Report results by batch size and finish. Keep all rows of a given order together.

### Scope and verification status

- The current ten-product catalog extends the original cabinet and panel scope. The approved quantity example ends at 50. The 100 and 1,000-unit cases are stress and sensitivity checks. The source route does not separately identify CNC, drilling or edge banding. The seven-stage chair study cannot verify those operations.
- FR-04 uses one P80 recommendation with the requested-date share and date range in the details. The latest material date across order lines gates release. Blank inputs assume stock is ready. No live stock balance or procurement integration is implied.
- For NFR-01 the [isolated local HTTP run](verification/http.json) used 200 requests for one to six chairs with an empty confirmed queue and 200 simulations per request. Every request took less than ten seconds. A separate 1,000-chair request used a 48-hour hold. The timings include local SQLite and JSON decoding and do not cover the entire expanded quantity range.
- FR-11 through FR-16 are evaluated using the [current study protocol](../experiments/V4.md). Keep the original single-schedule metrics separate.

### Reproduction commands

Run from the project root in the configured Python environment. The first command requires the original external files. The other commands work from the included training tables and test fixtures.

```text
python ml/audit_sources.py <Zenodo-workbook.xlsx> <research-folder>
python ml/train_cycle.py
python ml/train_equipment.py
python backend/tests/replay_workshop.py
python backend/tests/run_http.py --benchmark
```

The research folder contains the two Production timing files in `production-timing` and the two CSV exports from the scheduling workbook in `mto-scheduling`. For the regression suite, run `python -m unittest discover -s tests` from the backend directory. The replay and benchmark leave stored quotes unchanged.

[Machine evidence](../data/reference/zenodo-capacity-evidence.json) · [Drying evidence](../data/reference/drying-equipment-evidence.json) · [Metrics](../ml/models/equipment_metrics.json) · [Regression tests](../backend/tests/test_chair_equipment.py)
