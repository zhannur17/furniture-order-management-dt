# Chair workshop evaluation · 17 December 2026

The trained duration model with SimPy had the smallest mean absolute error in all six synthetic scenarios. More orders met the longer promises from B1. At high load with frequent disruptions, the hybrid method promised a date too early for **37.7%** of orders. The on-time hypothesis failed, which limits the use of these dates as commitments.

## Paired outcomes

The sample includes 36,000 order outcomes, with the same simulated completion used for all three forecasts. These are study scenarios for solid wood chairs, each with one to six units. The two disturbance settings reuse the same arrivals at each load. The pooled values below give every scenario equal weight.

| Method | MAE, working days | Signed bias, days | Exact day | Ready by promised date |
|---|---:|---:|---:|---:|
| Random Forest with SimPy | 0.429 | −0.251 | 70.9% | 79.2% |
| B1, fixed historical mean plus 20% | 2.054 | +1.596 | 13.0% | 88.1% |
| B2, nominal station capacity | 1.660 | −1.653 | 34.1% | 34.4% |

Negative bias means the promise tended to precede completion. The hybrid method combines all units, active work, tunnel cycles, coating holds and final packing. It ignores unknown future failures and material delays. B1's additional margin bought more time, at the cost of larger errors.

| Nominal load | Disruptions | Hybrid MAE | B1 MAE | B2 MAE | Hybrid on time | B1 on time | B2 on time |
|---|---|---:|---:|---:|---:|---:|---:|
| 70% | Normal | 0.206 | 1.334 | 0.393 | 93.3% | 94.1% | 72.8% |
| 70% | High | 0.478 | 1.317 | 0.717 | 83.4% | 86.3% | 60.1% |
| 85% | Normal | 0.262 | 2.450 | 1.047 | 87.1% | 94.4% | 38.7% |
| 85% | High | 0.541 | 2.062 | 1.782 | 77.2% | 85.7% | 22.3% |
| 95% | Normal | 0.387 | 2.163 | 2.528 | 71.9% | 80.8% | 8.7% |
| 95% | High | 0.701 | 3.001 | 3.493 | 62.3% | 87.3% | 3.8% |

The [summary](../experiments/evidence/summary.csv) includes MAPE, bias and variation across replications. All [24 paired comparisons](../experiments/evidence/tests.csv) use the replication as the statistical unit. Each scenario has 30 paired replications of 200 orders after a 20-weekday warm-up. A separate 100-order history per scenario supplies B1. Comparisons against B1 are conditional on that history. The one-sided signed-rank tests use Holm correction across all 24 comparisons. The [decision rule](../experiments/evidence/decisions.json) requires improvement over both baselines in at least four scenarios.

- **H1, smaller mean absolute error** received support in 6 of 6 scenarios.
- **H2, higher on-time share** received support in 0 of 6 scenarios.

The [buffer sensitivity table](../experiments/evidence/b1_sensitivity.csv) shows the effect of 10%, 20% and 30% buffers. The main analysis keeps the original 20% choice.

## What the test establishes

The [synthetic factory](../emulator/README.md) schedules work with its own implementation, resource clocks and random streams. Only complete order stages and already observed tunnel exits enter the twin's snapshot. Unobserved partial work can therefore be scheduled again. Process times for the emulator and fitted forecast come from different tables of the same study. Assumptions about chair construction and coating are shared. External confirmation requires independent factory logs with acceptance and final packing timestamps.

The [demand audit](../experiments/evidence/study-audit.json) found 21.07, 25.88 and 28.32 incoming chairs per working day. The load levels are relative to ideal capacity. Setups, failures and rework reduce effective throughput. At the highest offered load, an average of 40.3 earlier orders remained open before the last arrival under normal disruptions and 49.3 under high disruptions. These are finite stress runs with growing queues. The study cannot establish steady-state performance.

The [equipment diagnostic](../experiments/evidence/ks-check.json) showed a cutting-time variability mismatch (KS distance 0.316, approximate p = 0.000945). The normal variation setting was retained for the planned comparison. Check the cutting distribution against independent measurements before transferring this setup. Device measurements are rounded and come from the same source.

## Execution checks

- The [two complete runs](../experiments/evidence/repeatability.json) used eight and six workers. Ten deterministic files matched byte for byte. The hashes describe the original Windows outputs. Git copies use LF line endings, including the two JSON summaries. The two runtime tables are deliberately separated. A second audit replayed the emulator and verified 108,000 paired quotes, including the separate history and timing records.
- The [loopback HTTP benchmark](../experiments/evidence/latency.json) used temporary SQLite with no confirmed queue. Across 200 distinct one-to-six-chair estimates the 95th percentile was 0.066 seconds. The sum of measured HTTP times was 9.13 seconds. A separate 1,000-chair painted order with a 48-hour hold returned in 0.376 seconds. These measurements cover one deterministic forecast per request. They do not test 200 repeated simulations per order and do not establish a date confidence interval. Offline study timings exclude API work and amortize model initialization.
- Isolated HTTP tests passed on PostgreSQL 17 and SQLite, including concurrent reservations, stage guards and a workshop change before confirmation. Compose configuration and Linux dependency resolution passed. On 18 December the [Docker verification](15-docker-verification.md) confirmed startup, persistence after recreation and the Linux study audit.

## Separate training data

The [DIP-24 dataset](../experiments/DATASET.md) contains 15,000 additional simulated orders from independent streams. The target is the time until the final chair is packed. The model inputs exclude future outcomes, scenario identifiers and customer data. The existing manager model remains fitted to the earlier operation measurements. The [797 source records](../experiments/SOURCES.md) describe different types of production information. None provides the complete order-level validation required for a guarantee.

See the [experiment guide](../experiments/README.md) for reproduction commands. The statistics and interpretation remain subject to the team's review.
