"""Paired factory experiment tables for team review, following verification §§5–8."""

import csv
import json
import math
from collections import defaultdict
from numbers import Integral, Real
from pathlib import Path
from statistics import fmean, median, stdev

import numpy as np
from scipy.stats import rankdata, wilcoxon

METHODS = ("twin", "B1", "B2")
SCENARIOS = {f"{load}_{disturbance}" for load in ("low", "medium", "high")
             for disturbance in ("normal", "high")}
METRICS = ("mae", "mape_pct", "bias", "on_time_share")
FAMILY_SIZE = 24
ALPHA = 0.05
BOOTSTRAP_RESAMPLES = 10_000


def _paired_groups(rows):
    """One emulator outcome and one measured quote per method for every order."""
    groups = defaultdict(dict)
    for row in rows:
        scenario, rep, order_id = row["scenario"], row["replication"], row["order_id"]
        method, actual, predicted = row["method"], row["actual"], row["predicted"]
        seconds = row["seconds"]
        if scenario not in SCENARIOS or method not in METHODS:
            raise ValueError("Unrecognised scenario or method.")
        if not isinstance(rep, Integral) or isinstance(rep, bool) or rep < 0:
            raise ValueError("Replication identifiers must be nonnegative integers.")
        if not isinstance(order_id, str) or not order_id.strip():
            raise ValueError("Missing order identifier.")
        if row.get("warmup"):
            raise ValueError("Exclude warm-up orders before computing metrics.")
        if any(isinstance(d, bool) or not isinstance(d, Integral) or d < 1
               for d in (actual, predicted)):
            raise ValueError("Lead times must be positive whole working days.")
        if (isinstance(seconds, bool) or not isinstance(seconds, Real)
                or not math.isfinite(seconds) or seconds < 0):
            raise ValueError("Elapsed seconds must be finite and nonnegative.")
        observations = groups[scenario, int(rep)].setdefault(order_id, {})
        if method in observations:
            raise ValueError(f"Duplicate {method} observation for {scenario}/{rep}/{order_id}.")
        observations[method] = (int(actual), int(predicted), float(seconds))
    if not groups:
        raise ValueError("No orders to evaluate.")
    for (scenario, rep), orders in groups.items():
        for order_id, observations in orders.items():
            if len(observations) != len(METHODS) or len({a for a, _, _ in observations.values()}) != 1:
                raise ValueError(f"Missing method or conflicting outcome for {scenario}/{rep}/{order_id}.")
    return groups


def _metrics(values):
    errors = [predicted - actual for actual, predicted, _ in values]
    return {
        "mae": fmean(abs(error) for error in errors),
        "mape_pct": 100 * fmean(abs(predicted - actual) / actual for actual, predicted, _ in values),
        "bias": fmean(errors),
        "on_time_share": fmean(error >= 0 for error in errors),
    }


def _signed_rank(differences):
    """One-sided Wilcoxon P(W+ >= observed), excluding zero differences."""
    delta = np.asarray([d for d in differences if d != 0], dtype=float)
    n = len(delta)
    if n == 0:
        return {"nonzero_pairs": 0, "w_plus": 0, "w_minus": 0,
                "rank_biserial": 0.0, "p_raw": 1.0, "test_method": "all_zero"}
    # Average ranks are integers or half-integers. Doubling keeps ties exact.
    weights = (2 * rankdata(abs(delta), method="average")).astype(int)
    positive = int(weights[delta > 0].sum())
    total = int(weights.sum())
    if n <= 100:
        # Each sign allocation has probability 2**-n. Count allocations by
        # attainable W+ without materialising an exponential number of samples.
        counts = [1] + [0] * total
        limit = 0
        for weight in weights.tolist():
            for i in range(limit, -1, -1):
                counts[i + weight] += counts[i]
            limit += weight
        p = sum(counts[positive:]) / (1 << n)
        test_method = "exact_signed_rank"
    else:
        # Only exploratory runs larger than the planned design reach this path.
        p = float(wilcoxon(delta, alternative="greater", method="asymptotic").pvalue)
        test_method = "asymptotic_signed_rank"
    return {"nonzero_pairs": n, "w_plus": positive / 2, "w_minus": (total - positive) / 2,
            "rank_biserial": (2 * positive - total) / total, "p_raw": p,
            "test_method": test_method}


def _holm(tests):
    """Use the whole planned family, including missing tests as p=1 in previews."""
    adjusted = 0.0
    for index, test in enumerate(sorted(tests, key=lambda t: t["p_raw"])):
        adjusted = max(adjusted, (FAMILY_SIZE - index) * test["p_raw"])
        test["p_holm"] = min(adjusted, 1.0)


def _comparison(scenario, baseline, hypothesis, pairs, rng):
    metric, direction = ("mae", 1) if hypothesis == "H1" else ("on_time_share", -1)
    # Integer outcomes divided by equal per-pair sample sizes can create tiny
    # subtraction errors. Round differences before identifying zeros and ties.
    differences = [round(direction * (pair[baseline][metric] - pair["twin"][metric]), 12)
                   for pair in pairs]
    resamples = rng.choice(differences, size=(BOOTSTRAP_RESAMPLES, len(differences)))
    lo, hi = np.quantile(np.median(resamples, axis=1), [0.025, 0.975])
    return {
        "scenario": scenario, "hypothesis": hypothesis, "baseline": baseline,
        "metric": metric, "pairs": len(differences), **_signed_rank(differences),
        "median_difference": median(differences), "ci95_low": float(lo), "ci95_high": float(hi),
    }


def _write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def evaluate(rows, output: Path, *, seed: int, protocol_complete: bool = True):
    """Validate the comparison and export replication-level evidence for review."""
    groups = _paired_groups(rows)
    rng = np.random.default_rng(seed)
    replications, summary, tests, timing = [], [], [], []
    paired = defaultdict(list)
    durations = defaultdict(list)
    for (scenario, rep), orders in sorted(groups.items()):
        pair = {}
        for method in METHODS:
            values = [orders[oid][method] for oid in sorted(orders)]
            durations[scenario, method].extend(seconds for _, _, seconds in values)
            pair[method] = _metrics(values)
            replications.append({"scenario": scenario, "replication": rep, "method": method,
                                 "orders": len(orders), **pair[method]})
        paired[scenario].append(pair)

    for scenario, pairs in paired.items():
        for method in METHODS:
            summary_row = {"scenario": scenario, "method": method, "replications": len(pairs)}
            for metric in METRICS:
                samples = [pair[method][metric] for pair in pairs]
                summary_row[metric + "_mean"] = fmean(samples)
                summary_row[metric + "_sd"] = stdev(samples) if len(samples) > 1 else None
            summary.append(summary_row)
            times = sorted(durations[scenario, method])
            timing.append({"scenario": scenario, "method": method, "orders": len(times),
                           "mean_seconds": fmean(times),
                           "p95_seconds": times[math.ceil(0.95 * len(times)) - 1],
                           "share_within_10s": fmean(t <= 10 for t in times)})
        for hypothesis in ("H1", "H2"):
            for baseline in METHODS[1:]:
                tests.append(_comparison(scenario, baseline, hypothesis, pairs, rng))
    _holm(tests)

    full = (protocol_complete is True and set(paired) == SCENARIOS
            and all(len(pairs) == 30 for pairs in paired.values())
            and all(len(orders) == 200 for orders in groups.values()))
    decisions = {
        "full_design": full, "for_team_review": True, "orders_per_method": sum(map(len, groups.values())),
        "family_size": FAMILY_SIZE, "alpha": ALPHA, "seed": int(seed),
        "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
    }
    for hypothesis in ("H1", "H2"):
        outcomes = {}
        for scenario in paired:
            outcomes[scenario] = (all(t["p_holm"] < ALPHA for t in tests
                                      if t["hypothesis"] == hypothesis and t["scenario"] == scenario)
                                  if full else None)
        count = sum(outcomes.values()) if full else None
        decisions[hypothesis] = {
            "by_scenario": outcomes, "supported_count": count,
            "supported_overall": count >= 4 if full else None,
        }

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    for name, data in (("replications", replications), ("summary", summary),
                       ("tests", tests), ("timing", timing)):
        _write_csv(output / f"{name}.csv", data)
    (output / "decisions.json").write_text(
        json.dumps(decisions, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return decisions
