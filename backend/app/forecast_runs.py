"""DIP-21 / DIP-27. Paired, reproducible SimPy trials for one factory snapshot."""
from collections import Counter
from dataclasses import asdict, dataclass
from functools import lru_cache
from math import ceil, comb, log1p, sqrt

import numpy as np

from .factory_twin import simulate
from .factory_resources import capacities
from .ml_duration import ROUTE
from .reference_profile import is_reference_profile
from .reference_twin import simulate_reference

RUNS = 200
SEED = 20261217
ACTIVE = tuple(stage for stage in ROUTE if stage != "drying")


@dataclass(frozen=True)
class Conditions:
    """Normal scenario in docs/09-verification-plan.md, section 6.1."""
    service_cv: float = .15
    failure_interval_hours: float = 200
    mean_repair_hours: float = 3
    delivery_delay_probability: float = .05


@lru_cache(maxsize=1)
def interval_ranks():
    """One-based order statistic ranks for a two-sided 95% interval on P80."""
    # If X ~ Binomial(n, .8), exclude at most 2.5% from each tail.
    cumulative = 0.0
    lower = None
    for k in range(RUNS + 1):
        cumulative += comb(RUNS, k) * .8 ** k * .2 ** (RUNS - k)
        if lower is None and cumulative >= .025:
            lower = k
        if cumulative >= .975:
            return lower, k + 1


def summarize(completions, requested_date):
    """Nearest-rank quantiles of full-order packing times in workshop local time."""
    if len(completions) != RUNS:
        raise ValueError("All 200 schedules must finish before a date can be quoted.")
    ordered = sorted(range(RUNS), key=completions.__getitem__)
    times = [completions[i] for i in ordered]
    counts = Counter(t.date() for t in times)
    low, high = interval_ranks()
    rank = ceil(RUNS * .80)
    index = ordered[rank - 1]
    interval = (times[low - 1], times[high - 1])
    width = (interval[1] - interval[0]).total_seconds()
    return index, {
        "earliest": times[ceil(RUNS * .05) - 1].date(),
        "most_likely": times[ceil(RUNS * .50) - 1].date(),
        "p80": times[rank - 1].date(),
        "latest": times[ceil(RUNS * .95) - 1].date(),
        "probability_on_requested_date": sum(n for day, n in counts.items() if day <= requested_date) / RUNS,
    }, {
        "runs": RUNS, "seed": SEED, "p80_rank": rank, "representative_run": index + 1,
        "distinct_completions": len(set(times)), "distinct_dates": len(counts),
        "completion_counts": dict(counts),
        "p80_interval_days": tuple(t.date() for t in interval),
        "p80_interval_times": interval,
        "p80_interval_hours": width / 3600,
        "precision_target_met": width <= 12 * 3600,
    }


class ForecastTrials:
    """Each sample starts with the same open orders, shifts and material release."""

    def __init__(self, jobs, target, as_of, config, late_release=None, conditions=Conditions(), *, stage_cv=None):
        self.jobs = jobs
        self.target = target
        self.as_of = as_of
        self.config = config
        self.late_release = late_release
        self.conditions = conditions
        self.reference = is_reference_profile(config)
        self.machines, self.workers = capacities(config)
        self.targets = [job["id"] for job in jobs if job["id"][0] == target]
        self.nominal = np.array([[job["hours"].get(stage, 0) for stage in ACTIVE] for job in jobs])
        self.equipment = np.array([bool(config["stations"][stage]["machines"]) for stage in ACTIVE])
        self.sigma = sqrt(log1p(conditions.service_cv ** 2))
        self.stage_cv = stage_cv
        if stage_cv is not None:
            self.sigma = np.array([sqrt(log1p(stage_cv[s] ** 2)) for s in ACTIVE])

    def draw(self, index):
        # A fresh deterministic stream per trial also permits exact trace replay.
        rng = np.random.default_rng([SEED, index])
        settings = self.conditions
        delayed = self.late_release is not None and rng.random() < settings.delivery_delay_probability
        service = self.nominal * rng.lognormal(-self.sigma ** 2 / 2, self.sigma, self.nominal.shape)
        failures = rng.poisson(service * self.equipment / settings.failure_interval_hours)
        affected = failures.any(axis=1)
        repairs = rng.gamma(failures, settings.mean_repair_hours)
        hours = (service + repairs).tolist()
        jobs = []
        for i, original in enumerate(self.jobs):
            work = dict(zip(ACTIVE, hours[i]))
            work["drying"] = original["hours"].get("drying", 0)
            job = dict(original, hours=work)
            if affected[i]:
                job["repair_hours"] = dict(zip(ACTIVE, repairs[i].tolist()))
            if delayed and job["id"][0] == self.target:
                job["ready"] = self.late_release
            jobs.append(job)
        return jobs, bool(affected.any()), delayed

    def schedule(self, jobs, *, trace):
        if self.reference:
            return simulate_reference(jobs, self.as_of, self.config, trace=trace, production_calendar=True)
        return simulate(jobs, self.as_of, route=ROUTE, capacities=self.machines,
                        worker_capacities=self.workers, trace=trace), {}

    def score(self, index):
        jobs, failed, delayed = self.draw(index)
        results, _ = self.schedule(jobs, trace=False)
        return max(results[key]["finish"] for key in self.targets), failed, delayed

    def forecast(self, requested_date):
        scores = [self.score(i) for i in range(RUNS)]
        completions, disruptions, late = zip(*scores)
        index, dates, diagnostics = summarize(completions, requested_date)
        diagnostics.update(disruption_runs=sum(disruptions), delayed_delivery_runs=sum(late))
        # Reconstruct only the selected realization. No extra draw enters the sample.
        jobs, _, _ = self.draw(index)
        results, summary = self.schedule(jobs, trace=True)
        if max(results[key]["finish"] for key in self.targets) != completions[index]:
            raise RuntimeError("The P80 route could not be reproduced.")
        summary["scenario_settings"] = asdict(self.conditions)
        if self.stage_cv is not None:
            summary["scenario_settings"]["service_cv"] = {s: self.stage_cv[s] for s in ACTIVE}
        return results, summary, dates, diagnostics
