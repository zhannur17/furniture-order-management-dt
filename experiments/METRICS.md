# How to read a factory experiment

The runner compares the trained duration model and deterministic SimPy scheduler (`twin`) with the historical rule (`B1`) and static capacity rule (`B2`). All three see the same evaluated orders. Every observed completion in these tables comes from the separate factory emulator. Findings describe the configured synthetic scenarios. The team should review the run configuration and the evidence for the workshop assumptions before using a result in the thesis.

## Input and checks

Call `experiments.metrics.evaluate(rows, output, seed=seed)` from the project root. Each row supplies a scenario, integer replication identifier, order identifier, method, actual and predicted lead times in whole working days (at least one), and elapsed seconds. The runner excludes history and warm-up orders before evaluation. The evaluator requires exactly one row per method and a single shared outcome for each scenario, replication and order. A missing comparison, duplicate, conflicting actual, marked warm-up order, invalid lead time or invalid duration stops the export.

## Tables

| File | Meaning |
|---|---|
| `replications.csv` | One row per scenario, replication and method. The unit of analysis is the replication because orders share production queues. |
| `summary.csv` | Each scenario and method has equal-weight replication means and sample standard deviations. The standard deviation is blank for one replication. |
| `tests.csv` | One-sided paired tests, effect sizes, raw and Holm-adjusted p-values, and bootstrap intervals for paired medians. |
| `decisions.json` | Separate H1 and H2 results by scenario and overall, the analysis seed and the review flag. |
| `timing.csv` | Measured mean and nearest-rank 95th percentile in seconds, with the fraction of quotes taking at most 10 seconds. These times cover the measured estimate operation and depend on the machine. |

For each order let `e = predicted − actual`. MAE is the mean of `abs(e)`, MAPE is the mean of `100 × abs(e) / actual`, and bias is the mean signed error. A positive bias means promises tend to fall after completion. The on-time share is the fraction with `e ≥ 0`. It ranges from zero to one. A generous promise can improve that share while increasing error. Read both measures together.

## Paired inference

For H1 subtract the twin MAE from baseline MAE. For H2 subtract baseline on-time share from the twin share. Positive differences favour the twin. Rounding the paired differences to 12 decimals prevents floating-point subtraction from separating tied ranks. The one-sided Wilcoxon signed-rank test drops zero differences and assigns average ranks to equal absolute differences. Its interpretation as a location test assumes independent replications and a symmetric distribution of paired differences about the null centre.

The test counts all possible sign allocations by dynamic programming on doubled ranks. This gives the exact upper-tail probability, including ties, for the planned 30 replications. Exploratory runs above 100 nonzero pairs use SciPy's asymptotic Wilcoxon test. Rank-biserial correlation is `(W+ − W−) / (W+ + W−)`. For all-zero differences the table records p = 1 and effect = 0 by convention. The median and its 95% percentile interval include zeros. The interval uses 10,000 seeded resamples of whole paired replications. It describes the paired median before multiplicity adjustment.

Holm correction covers all 24 planned comparisons across six scenarios, two hypotheses and two baselines. A scenario supports a hypothesis when both adjusted p-values are below 0.05. Overall support requires at least four of six scenarios. Partial runs retain the 24-test correction with missing tests assigned p = 1 and leave inferential decisions null. The planned design requires all six load and disturbance combinations, 30 replications in each and 200 evaluated orders per replication.

The metric rows describe the sample size. For a sensitivity run or any other departure from the study protocol, pass `protocol_complete=False` to suppress decisions even when all 36,000 evaluated orders are present.

## Reproduction check

Run `python -m unittest discover -s experiments/tests -p test_metrics.py -v` with the project's Python environment. The tests include known arithmetic, an exact tied-rank probability, rejection of mismatched outcomes and an artificial full-size fixture with different H1 and H2 outcomes. The fixture checks the decision rules only. The runner must generate the research results separately.
