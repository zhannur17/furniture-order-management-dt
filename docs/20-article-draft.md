# Forecasting furniture order completion with measured operation times and a discrete-event digital twin

**Zhannur Meirambek and Ayazhan Orynbasar · SE-2412**

Working manuscript for joint review · YouTrack DIP-35 · Commission DIP-24. Full paired experiment. No submission or author approval is implied.

## Abstract

A factory manager needs a date for the last packed unit of an order. We evaluated a Random Forest operation-time estimator coupled to a SimPy workshop model against a buffered historical mean and a static capacity calculation. A separately specified chair factory supplied simulated outcomes for 36,000 matched order cases in six production scenarios. The combined estimator achieved a mean absolute error of 1.42 working days, compared with 4.40 and 3.91 for the two baselines. The independent emulator completed 51.2% of these cases by the proposed 80th-percentile date. The difference between the nominal 80% level and observed simulation coverage limits the use of this rule for customer commitments. The study measures transfer across simulated workshops. Real-order accuracy requires a separate cohort of confirmed orders with final packing timestamps.

## 1. Decision problem

An order may contain identical units that progress through the same route in parallel. Painting needs staffed time, while coating holds can continue overnight. Summing mean task times ignores queueing and overlap. Extrapolating a published supplier lead time ignores the workload and the release conditions. We ask whether a state-aware forecast reduces absolute error (H1) and improves on-time share (H2) relative to both baselines. The two criteria reward different behaviour. A long allowance can improve on-time share while making the estimated date less useful for planning.

## 2. Data and model

The operation study [1] supplies 33 measured pre-intervention values for each of seven stages. Grouping by sample index keeps indices 1–25 in training and 26–33 in testing. A 200-tree Random Forest uses the operation name. A separate forest uses 342 equipment observations from the same study to estimate relative speed by device. Its holdout comprises the last eight sample indices per device. After evaluation, both models are refitted on their respective full tables. Neither dataset links a complete order to acceptance and final packing. No emulator result or requested date enters training.

The reference scheduler uses a composite resource profile, Almaty weekday shifts from 09:00 to 17:00, setup allowances, a 50-minute break and documented holiday closures. Every active operation requires an available worker and, where applicable, a machine. Eligible coated chairs use a batch tunnel followed by a minimum external hold [2, 3]. Unmeasured space is treated as a capacity requirement. Reported supplier dates gate release of the whole order. The comparison uses ready materials at quotation. For each quote, 200 SimPy schedules share the same initial order snapshot. The 160th ordered time at which the final unit leaves packing determines the P80 date. The other simulated quantiles remain diagnostic.

### Independent comparison workshop

A separate event dispatcher uses the existing-process chair study from Lima [4]. Its seven operators staff four machines and three manual positions. The shared circular saw requires 54 working minutes per chair on a 390-minute productive shift. We define offered loads against this bottleneck, a change from the proposal's assembly reference. The emulator includes changeovers, supplier shortages, failures, rework and two coating passes. The order's coating floor is a shared input. Packing throughput and rework assumptions require transfer from other sources, listed in the [emulator notes](../emulator/UPC.md). The emulator is an independent implementation with a different equipment roster. It cannot represent a directly observed outcome for the reference facility.

We checked nine groups of twelve measured operation times. The first six measurements in each group established the reference mean and the remaining six served as checks. No individual Kolmogorov–Smirnov comparison rejected after Holm correction at 5%. The pooled exploratory comparison flagged a mismatch (D = 0.259, p ≈ 0.00109). The common 15% variability assumption may overstate dispersion. Small samples and within-operation normalisation limit this diagnostic.

## 3. Experimental design

The comparison crosses 70%, 85% and 95% offered load with normal and high disruptions. Each scenario has 30 independent replications. Each replication includes a warm-up of 20 open days and 200 new orders for one to six solid-wood chairs. All 200 post-warm-up arrivals in each stream were scored. Common demand seeds pair disturbance settings. For each matched order the three methods are scored against the same final packing event. The experimental unit for inference is a complete replication. An individual forecast trial is not an independent factory observation.

B1 uses the rounded mean of 100 separate historical emulator orders per scenario multiplied by 1.20. B2 uses nominal work, booked orders, equipment capacity and coating holds with no live execution feedback. B2 pools productive hours within a workday. The proposed forecast receives the stages completed for preceding orders and the known start of a current hold. This snapshot operates at order level. Within a partly completed lot, a subset of units may reserve more work than remains.

The primary MAE, MAPE and signed bias use inclusive open-day lead times. Positive bias means that the forecast was later than packing. We compare replication-level differences using one-sided paired Wilcoxon signed-rank tests, with zeros removed and tied absolute ranks averaged. Holm correction covers 24 comparisons across both hypotheses. For each scenario both comparisons must favour the combined system at adjusted p < 0.05. Overall support requires four scenarios. We report matched rank-biserial effects and 95% percentile intervals for median paired differences from 10,000 bootstrap resamples.

## 4. Results

The operation forest's held-out MAE was 2.994 minutes against 2.992 for the stage mean. The device forest scored 2.121 minutes against 2.119 for device means. Neither test establishes an advantage for the forest alone. The order-level experiment evaluates the combined system, which also has access to production feedback.

| Method | MAE, working days | MAPE | Bias, working days | Packed by date |
|---|---:|---:|---:|---:|
| RF + SimPy | 1.422 | 18.5% | -0.827 | 51.2% |
| B1 | 4.404 | 86.8% | +2.104 | 75.3% |
| B2 | 3.910 | 39.2% | -3.905 | 18.3% |

| Offered load / disruption | Twin MAE | B1 MAE | B2 MAE | Twin on time |
|---|---:|---:|---:|---:|
| 85% / normal | 1.14 | 2.65 | 2.90 | 53.4% |
| 85% / high | 1.42 | 3.27 | 3.74 | 49.3% |
| 70% / normal | 0.81 | 2.10 | 1.35 | 59.6% |
| 70% / high | 1.00 | 2.18 | 1.74 | 56.4% |
| 95% / normal | 1.83 | 7.34 | 5.99 | 46.8% |
| 95% / high | 2.33 | 8.89 | 7.75 | 42.0% |

H1 met the joint threshold in all six scenarios and was supported overall. H2 did not meet it in any scenario. The following comparisons concern 95% load and high disruptions. Positive effects favour the twin. Median differences use working days for H1 and proportions for H2. The [full comparison table](../experiments/evidence-v4-full/tests.csv) gives all 24 tests.

| Test / baseline | Median difference | 95% interval | Rank-biserial effect | Holm p |
|---|---:|---:|---:|---:|
| H1 / B1 | +6.540 | [+4.565, +8.760] | +1.000 | 2.24e-08 |
| H1 / B2 | +4.335 | [+2.725, +6.480] | +1.000 | 2.24e-08 |
| H2 / B1 | -0.455 | [-0.500, -0.378] | -0.974 | 1 |
| H2 / B2 | +0.358 | [+0.305, +0.415] | +1.000 | 2.24e-08 |

### Date policy and coverage

For the calendar-day analysis we compare the mean simulated completion instant, P80 and P90. The mean date rolls to the next workday when it falls on a closure. The manager interface continues to present one P80 recommendation.

| Policy | Calendar-day MAE | Packed by date |
|---|---:|---:|
| MEAN | 2.132 | 51.0% |
| P80 | 2.135 | 51.2% |
| P90 | 2.086 | 53.4% |

An exploratory calibration split kept the first 15 replications per scenario for estimating an allowance and the last 15 for evaluation. A pooled empirical 80th percentile of calendar-day lateness yielded an allowance of 3 days. On 18,000 held-out cases coverage changed from 51.2% to 81.2%, while MAE changed from 2.21 to 3.03 calendar days. We had seen aggregate results before designing this diagnostic. It does not provide independent confirmation. The allowance has not been applied to customer dates.

### Sensitivity and scale

We held the 110th arrival in each replication and its emulator outcome fixed. We varied all active durations or the mean number of cutting workers. Integer rosters of one to three cutters achieve the designated percentage over 30 replications. Each row aggregates 180 cases per setting. Differences are relative to the unperturbed cases. Positive changes in MAE mean worse error. Coverage differences are percentage points.

| Perturbation | Duration ΔMAE, days | Duration Δcoverage | Crew ΔMAE, days | Crew Δcoverage |
|---|---:|---:|---:|---:|
| -30% | +1.81 | -18.9 | +1.92 | +29.4 |
| -20% | +1.12 | -14.4 | +1.27 | +22.2 |
| -10% | +0.66 | -8.9 | +0.42 | +10.6 |
| +10% | -0.33 | +10.6 | +0.43 | -2.2 |
| +20% | -0.40 | +20.6 | +1.04 | -2.8 |
| +30% | -0.22 | +30.6 | +1.20 | -7.2 |

A separate empty-queue replay tested one order of 100 painted chairs released on 23 December 2026. The reference P80 was 13 January 2027. The external workshop's P80 was 21 January under normal disruptions and 22 January under high disruptions. None of its 400 runs finished by the reference date. Design, operations and equipment differ, so this contrast cannot identify a single causal factor or a real supplier lead time.

### Precision and runtime

At 200 trials, 36 of 40 catalog checks met the maximum 12-hour width for the 95% sampling interval of P80. In the four flagged checks, the interval crossed a shift closure. Each met the target at 6,400 independent follow-up runs. These additional runs are offline checks. The manager path retains 200 trials. A separate isolated HTTP benchmark of 200 small requests had a 0.095 second 95th percentile and a 0.983 second maximum. One 1,000-chair request took 6.831 seconds. These timings apply to a local empty-queue test with SQLite.

## 5. Interpretation and limits

In a post-study [controlled comparison](../experiments/ablation-v4.json), we replaced the two forest estimates by the operation means and relative device means from the same measurements. We kept queue state, geometry, drying rules, staffing and the 200 trial streams unchanged. For the 110th arrival in every replication the two schedules produced the same P80 calendar date in all 180 cases. This result does not imply identical completion times. It prevents attribution of the observed improvement over B1 and B2 to the forest alone. The evidence supports evaluating the combined schedule and state feedback. A richer learning task requires measured product and batch attributes tied to outcomes.

An empirical quantile inside one simulator can be precise and still miss a different factory's packing dates. Inventory assumptions, workstation differences, unrecorded progress and the service-time dispersion model can each affect transfer.

The manager catalog includes ten products. The paired study only supports conclusions about the defined small chair scenarios. The independent emulator does not identify dimensional, armrest or backrest effects. The large-lot replay is a stress check. Neither study includes customer delivery or installation. The next field evaluation requires a mature cohort from one workshop, original frozen quotes, material and queue snapshots, actual shifts and verified final packing records. Split observations by time and keep an entire order together. Report late and unresolved orders separately to avoid evaluating only the fastest completions.

## 6. Reproducibility and references

The [experiment protocol](../experiments/V4.md), [data and model audit](verification/ml-data-check.json), [calibration protocol](../experiments/CALIBRATION.md) and [quality checks](19-commission-checks.md) describe the inputs and code. The analysis uses versioned data and seeds. The 1,800-case pilot is a subset of the full experiment and must never be added to the sample count.

1. Cabrejo Velazco, A. A. (2026). [Data — Hypothesis Test / Simulation / VSM](https://doi.org/10.5281/zenodo.18778397). Zenodo. CC BY 4.0.
2. Ancog, A. C. (2003). [Gender and Technology](https://pidswebs.pids.gov.ph/CDN/PUBLICATIONS/pidsrp0207.pdf), p. 50. Philippine Institute for Development Studies.
3. UNIDO. [Furniture and Joinery Industries for Developing Countries](https://downloads.unido.org/ot/48/20/4820340/15001-20000_17525.pdf), p. 213.
4. Valenzuela Leandro & Castro Chara (2024). [Wooden-chair production case study](https://hdl.handle.net/10757/673182), Universidad Peruana de Ciencias Aplicadas. The [transcribed data](../emulator/upc_chairs.json) are attributed under CC BY-NC-SA 4.0.
