# Commission 9 · Implementation checks

**Scope as of 23 December 2026.** The target is the final packing date for the complete order. A worker can report a production stage and a named station. No direct machine connection, live sensor feed or 3D product configurator is included. The research demonstration runs locally. GitHub publication and author approval of the manuscript are separate steps.

## Assignment and evidence

Use the [integration plan](21-team-handoff.md) for the complete set of YouTrack IDs. These are the commission's dates. The internal dates in YouTrack were retained, including the earlier internal January milestones. A completed check does not prove completion before an earlier deadline.

| Commission ID · due | Owner · YouTrack | Evidence and limits |
|---|---|---|
| 16 · 05 Dec 2026 | Zhannur · 20 | [Production assumptions, worker positions and equipment sources](18-factory-assumptions.md). The model uses a composite reference workshop. |
| 17 · 17 Dec 2026 | Zhannur · 21, 27 | [200-run scheduler](../backend/app/forecast_runs.py), [convergence](verification/convergence.csv) and [HTTP timing](verification/http.json). Four catalog cases fail the sampling criterion at 200 trials. |
| 18 · 15 Jan 2027 | Zhannur · 34 | [Mean, P80 and P90 by scenario](../experiments/evidence-v4-full/coverage.csv) and [held-out calibration](../experiments/calibration-v4-full.json). Real packing records remain unavailable. |
| 19 · 07 Jan 2027 | Zhannur · 32 | [Paired statistics](../experiments/evidence-v4-full/tests.csv) and [H1/H2 decisions](../experiments/evidence-v4-full/decisions.json). A negative result is an outcome of the test. |
| 20 · 17 Dec 2026 | Ayazhan · 25 | [Independent chair emulator](../emulator/UPC.md) with changeovers, shortages, failures, rework and a [KS diagnostic](../emulator/ks-upc.json). The pooled check found a distribution mismatch. |
| 21 · 17 Dec 2026 | Ayazhan · 26 | [Order generator](../experiments/generator.py), six load and disturbance combinations, [shared seeds and stream counts](../experiments/evidence-v4-full/streams.csv). |
| 22 · 24 Dec 2026 | Ayazhan · 28 | [FastAPI and PostgreSQL](08-prototype-and-api.md). API requests, order confirmation, material release, stage gates, resource conflicts and persistence were checked separately. |
| 23 · 07 Jan 2027 | Ayazhan · 30, 31 | [Paired Docker protocol](../experiments/V4.md) and [replay audit](verification/v4-audit.json). B1 and B2 use the same order IDs and simulated outcomes as the current twin. |
| 24 · 31 Jan 2027 | Both · 35 | [English manuscript](20-article-draft.md). Both authors must review the data interpretation and submission requirements. No submission is recorded. |
| 25 · 07 Jan 2027 | Zhannur · 33 | [Robustness study](../experiments/evidence-v4-full/sensitivity.csv). One fixed case in each of 180 streams. Times and mean cutting staff vary separately by ±10%, ±20% and ±30%. |

## Forecast acceptance

The [full study](20-article-draft.md) covered 36,000 simulated orders of one to six chairs. The reference method reduced mean absolute error to 1.42 working days, compared with 4.40 for B1 and 3.91 for B2. It passed the paired accuracy criterion in all six scenarios and the on-time criterion against both baselines in none. The emulator completed 51.2% of orders by the proposed P80 date. This study does not establish performance on real orders or the other nine product types.

An [exploratory split](../experiments/calibration-v4-full.json) used 18,000 cases to select a three-calendar-day allowance. Among the remaining 18,000 cases, coverage rose from 51.2% to 81.2% and mean absolute error rose from 2.21 to 3.03 calendar days. This adjustment is disabled in the manager interface. Validate the policy on verified packing records before changing the default.

**Contribution of machine learning.** The [ablation](../experiments/ablation-v4.json) replaced both fitted time models with operation and device means while keeping the queue, calendar, workload rules and SimPy streams identical. The 180 selected cases produced 180 matching calendar dates. The result does not support a claim that the forest alone improves order dates. The model still supplies processing times to the application. A richer training dataset would need measurements tied to actual product attributes and outcomes.

The [refit check](verification/ml-data-check.json) compares model bytes, predictions and held-out metrics against a fresh fit from the measured sources. The deployed unit-cycle forest uses 231 pre-intervention time observations. Device speed uses 342 measurements. These are two tables of one published study. The training script excludes synthetic orders and requested dates. The synthetic files retained under the old DIP-24 name are historical experimental fixtures assigned to DIP-26 for the handoff.

The [40-case grid](verification/catalog.csv) spans ten furniture types and quantities of 1, 7, 25 and 50. Each replay has the same two preceding orders and 200 trials. A 95% nonparametric sampling interval uses ranks 149 and 172 of the packing timestamps. The width is measured in elapsed hours. A shift closure between these ranks can turn minutes of additional work into several days.

| Flagged case | Width at 200 | Independent width at 6,400 |
|---|---:|---:|
| 7 kitchens | 113.16 h | 0.33 h |
| 50 kitchens | 65.69 h | 0.50 h |
| 25 individual kitchen cabinets | 44.33 h | 0.008 h |
| 50 desks | 112.32 h | 0.004 h |

The independent follow-up uses streams beginning at index 10,000 and fixed checkpoints. It does not replace the 200-run P80 estimate or its interval. For seven kitchens the date moved from 5 January to 31 December in the larger run. When the 12-hour bound is missed, a manager sees a review warning. Never describe the grid as a universal pass.

[Specific replays](verification/examples.csv) include seven extendable tables quoted on 22 December and 100 and 1,000 chairs quoted on 23 December. The respective P80 dates were 24 December 2026, 13 January 2027 and 3 June 2027. These are fixed test snapshots. A saved estimate from an older model is not overwritten.

The [large-lot transfer check](verification/bulk-transfer.json) uses one empty-queue order of 100 coated chairs. The reference model selected 13 January. A second workshop under normal and high disruption selected 21 January and 22 January. None of its 400 simulated completions met the reference date. This is a sensitivity result across different workshop assumptions, not an observed sales lead time.

## Additional interface and quality checks

- **DIP-22, 23 and 29.** Ten type-specific parameter sets. Each has a [photo reference](../frontend/catalog-photos.json) with separate source and license metadata. Media are not bundled. The workshop shows the selected order, its route, equipment and remaining planned time. Actual assignments are reported by staff.
- **NFR-01.** [Loopback test](verification/http.json) with an isolated SQLite store and no backlog. All 200 small requests completed in under 10 seconds. P95 was 0.095 s and maximum was 0.983 s. One separate request for 1,000 painted chairs took 6.831 s. These timings do not guarantee the same bound for the 5,000-unit UI limit, concurrent requests or a large queue.
- **NFR-05.** [Core statement coverage](verification/backend-coverage.txt) is 86.32% across the backend app. Four wall-clock tests run separately without profiling. The nine HTTP tests run in an isolated service. Instrumentation slowed two checks beyond 10 seconds and is unsuitable for measuring latency. This report does not certify every module or PEP 8 compliance.
- **Architecture and scope.** The original proposal described cabinet and panel products and separate edge-banding, drilling and CNC operations. The current ten-product workload extension uses the documented seven-stage chair route with conditional steps. Those separate panel operations have no verified timings. The manager frontend is JavaScript with Three.js. The interface presents one P80 with diagnostics. Compare the three forecasts on the same simulated order on the study page.
- **Remaining external evidence.** The system has no verified cohort of actual completed orders or measured inventory for a single factory. Material dates can be provided by a manager. Unspecified availability and sufficient holding space remain assumptions. The three-person usability exercise and both authors’ sign-off require real participants. The local handoff includes no production access credentials or customer database.

The separate [three-person walkthrough](verification/acceptance.md) supplies a standard task, timing rules and an empty observation sheet. No participant outcomes have been fabricated.

## Reproduce

Use the project dependencies. Run from the repository root unless the commands change folders. The Docker study needs an unused output folder. Keep the synthetic test cohort and any real cohort separate.

```text
python ml/verify_refit.py
python backend/tests/commission_check.py
python backend/tests/run_http.py
python backend/tests/run_http.py --benchmark
python -m experiments.bulk_check
python -m experiments.ablation
python -m experiments.v4_audit experiments/evidence-v4-full
python -m unittest discover -s emulator/tests
python -m unittest discover -s experiments/tests
python -m unittest discover -s ml/tests
node --test frontend/tests/*.mjs
node demo/check_workshop.mjs
cd backend
python -m unittest discover -s tests
python -m pip install coverage==7.10.7
python tests/coverage_core.py
```

See [the experiment guide](../experiments/V4.md) for container commands and [calibration](../experiments/CALIBRATION.md) for the verified factory export format. The previously published single-schedule design and the pilot results are historical comparators only.
