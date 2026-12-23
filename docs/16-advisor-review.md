# Sylva Twin · Advisor review

Updated on 23 December 2026. Forecasts end at final packing. Use the [commission checklist](19-commission-checks.md) and the [current paired study](../experiments/V4.md) for this version. Earlier dates below are explicitly historical.

## Five-minute demonstration

1. **Ayazhan · 45 seconds.** Start Docker Desktop and open [START-ADVISOR.cmd](../START-ADVISOR.cmd) on Windows. Use [Orders](http://127.0.0.1:8090/#orders) to show the three demonstration records in PostgreSQL. Open the bulk estimate. Explain the distinction between the requested date, the forecast and a manager's confirmed commitment.
2. **Zhannur · 60 seconds.** In [New order](http://127.0.0.1:8090/#new), start with a wooden chair in solid wood, painted finish and 48 hours for the coating. Set a future customer date. Calculate the estimate and explain how the trained Random Forest supplies operation durations and SimPy schedules workers, machines, the queue and every unit through final packing. Open the P80 details. Discuss the effect of ambient drying on an order for seven tables.
3. **Zhannur · 75 seconds.** Open the small painted order. In **Production updates**, show the stage reported by the manager. Click a machine and choose **Preview operation**. Use **Follow one unit** to move through its assigned operations, then inspect the drying step. Show the time remaining to the planned finish. Switch to the unfinished chairs and compare the shorter route. Reload the page to show persistence. The slider changes the preview only. Stage starts follow shift rules and the coating minimum cannot be skipped.
4. **Ayazhan · 60 seconds.** Show [the API](http://127.0.0.1:8091/docs) and [Study results](http://127.0.0.1:8090/defense/). Explain the independent emulator, the matched order streams, both baseline methods and the six scenarios. Switch from the pooled results to high load with high disruptions.
5. **Together · 60 seconds.** Compare same-order forecasts and coverage. Discuss the different workshops and show the independent 100-chair transfer check. Emphasise that customer calibration requires verified packing records.

The first launch uses an empty advisor database and the wooden-chair profile. It creates the bulk estimate before any commitments, followed by two small orders. It starts cutting only if the API permits it. The script preserves existing orders on later runs. Create a fresh small order for the live walkthrough if the saved schedule has elapsed. Avoid the historical SQL sample profile, which predates the hybrid forecast.

## Commission requirements

The sheet numbers and current tracker IDs differ. Coverage refers to implementation and evidence in this build. Tracker status is managed separately.

| Sheet | Current YouTrack | Owner | Assessment and evidence |
|---|---|---|---|
| 16 | [20](https://furniture-dt.youtrack.cloud/issue/DIP-20) | Zhannur | **Demonstrated for chairs.** [Sources and assumptions](../REFERENCE-FORECAST-RU.md) distinguish measured inputs from choices. The tunnel holds up to 50 chairs per cycle of 25 minutes. Holding space after the tunnel remains an assumption. |
| 17 | [21](https://furniture-dt.youtrack.cloud/issue/DIP-21) | Zhannur | [Sampling precision](verification/convergence.csv). 36/40 grid points met the 12-hour target at 200 trials. An independent 6,400-trial follow-up passed for the four flagged points. [HTTP times](verification/http.json) are measured separately. |
| 18 | [34](https://furniture-dt.youtrack.cloud/issue/DIP-34) | Zhannur | Mean, P80 and P90 in [the study](../experiments/V4.md). [Offline calibration](../experiments/CALIBRATION.md) separates streams. Real-order validation remains open. |
| 19 | [32](https://furniture-dt.youtrack.cloud/issue/DIP-32) | Zhannur | The v4 study reports 24 paired one-sided Wilcoxon comparisons with Holm adjustment, effect sizes and bootstrap intervals. [Current analysis](19-commission-checks.md). |
| 20 | [25](https://furniture-dt.youtrack.cloud/issue/DIP-25) | Ayazhan | [Independent chair emulator](../emulator/UPC.md). Different factory, events and parameter sources. The pooled variability diagnostic shows disagreement. |
| 21 | [26](https://furniture-dt.youtrack.cloud/issue/DIP-26) | Ayazhan | **Demonstrated.** [Three load levels](../experiments/design.json) at 70%, 85% and 95% cross two disruption levels. The runner pairs common demand with separate factory streams. |
| 22 | [28](https://furniture-dt.youtrack.cloud/issue/DIP-28) | Ayazhan | **Demonstrated.** [FastAPI](../backend/app/main.py) and [PostgreSQL](../backend/app/db.py) store estimates, confirmations and production history. See [persistence checks](15-docker-verification.md). |
| 23 | [30](https://furniture-dt.youtrack.cloud/issue/DIP-30), [31](https://furniture-dt.youtrack.cloud/issue/DIP-31) | Ayazhan | [Docker comparison](../experiments/V4.md) pairs B1 and B2 with the current RF and 200-run SimPy forecast. Check the recorded mode and sample count. |
| 24 | [35](https://furniture-dt.youtrack.cloud/issue/DIP-35) | Both | [Manuscript draft](20-article-draft.md) awaits both authors’ review. YouTrack DIP-24 is about measured operation data. |
| 25 | [33](https://furniture-dt.youtrack.cloud/issue/DIP-33) | Zhannur | Duration and cutting-crew perturbations of ±10%, ±20%, ±30% use fixed emulator outcomes for one prespecified order per stream. Crew changes are balanced over 30 repetitions. |

## Historical chair experiment with one schedule per order

| Method | Mean absolute error in workdays | Ready by the promised date |
|---|---:|---:|
| Random Forest + SimPy | 0.429 | 79.2% |
| B1, historical mean with 20% buffer | 2.054 | 88.1% |
| B2, static capacity and bookings | 1.660 | 34.4% |

The [scenario summaries](../experiments/evidence/summary.csv) cover orders of one to six chairs. The bulk example tests capacity and runtime. It supplies no evidence of prediction accuracy at that volume. B2 shares the operation-time inputs. The experiment evaluates the combined system and cannot isolate the contribution of machine learning.

The [operation model](../ml/models/metrics.json) uses 231 paired measurements from Zenodo. On 126 held-out observations the Random Forest had a mean absolute error of 5.319 minutes. The group mean achieved 5.200 minutes. A claim that the fitted model alone is more accurate would be unsupported. Validation on real orders from acceptance through packing remains open.

The [offline diagnostic](../demo/advisor_timing.json) and [HTTP benchmark](../experiments/evidence/latency.json) record the earlier one-schedule version. See the [current P80 checks](17-catalog-planning.md) for the 200-trial manager API. The six-scenario accuracy results above apply to the historical version.

In **Calculated route**, each of the 16 reference locations can be selected in Three.js. A tool shows only its work on the current order, so an unassigned machine may be processing other orders. Manual positions stand for worker slots. The curing rack shows up to seven representative pieces and does not define capacity. The panel shows the scheduled count. A shared tunnel load is distinct from the subsequent passive hold. A stage can have several operations in progress across different units. **Follow one unit** selects one unit with the most recorded operations, visits their start times in sequence, and leaves the preview at its final operation.

In **Production updates**, staff can report a stage and specify which machines or work positions are active. An unassigned device has no reported state for this order. Active resources cannot be claimed simultaneously by two orders. No machine telemetry or product configurator is involved. [Ten product categories](../backend/app/catalog.py) have their own controls and [credited photo references](../frontend/catalog-photos.json).

## Rehearsal checks

The saved run from 18 December scheduled 1,000 painted chairs for 1 February 2027, with 3 February requested. All 8,000 scheduled events were checked. Each chair had at least 48 hours of passive curing and no worker exceeded eight hours per day. Start time, backlog and workshop inputs can change this result.

From the project root on Windows with Docker Desktop running, the first command launches the demo. The second checks the running site with Python 3.11 or newer and the standard library. The last command needs the pinned [backend packages](../backend/requirements.txt).

```powershell
.\START-ADVISOR.ps1
python demo/verify_advisor.py
python demo/advisor_timing.py
```

The launcher uses local ports 8090 and 8091 and Compose project `sylva-advisor`. Run `docker compose -p sylva-advisor stop` to stop that project while retaining the volumes. Order records and browser state stay local. The source includes fixtures and launch instructions to reproduce the demonstration.
