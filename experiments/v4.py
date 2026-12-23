"""Current RF + SimPy study. Use python -m experiments.v4 --output results/v4."""
import argparse
from bisect import bisect_left
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import fmean
from time import perf_counter

from .baselines import StaticBook, b1
from .generator import EPOCH, SHIFT_HOURS, generate
from .runner import ROOT, derive, observations, table, weekday_index

from app.estimation import _jobs
from app.factory_twin import BREAK_END, BREAK_START, DAILY_SETUP, HOUR
from app.forecast_runs import ForecastTrials, RUNS, SEED, summarize
from app.ml_duration import cycle_durations, equipment_durations
from app.reference_profile import reference_profile
from app.schemas import Item
from app.work_calendar import holiday_dates
from emulator.independent import NOMINAL_CHAIRS_PER_DAY, simulate

DESIGN = {
    "seed": 20261223,
    "loads": {"low": .70, "medium": .85, "high": .95},
    "disturbances": ["normal", "high"],
    "nominal_chairs_per_day": NOMINAL_CHAIRS_PER_DAY,
    "replications": 30,
    "orders": 200,
    "warmup_days": 20,
    "history_orders": 100,
    "b1_buffer": .20,
    "trials": 200,
    "sample_positions": list(range(10, 201, 20)),
    "sensitivity_position": 110,
    "perturbations_pct": [-30, -20, -10, 10, 20, 30],
}


class Workdays:
    """Map inclusive open-day leads and the static order book onto local dates."""

    def __init__(self):
        self.days = []
        day = EPOCH.date()
        while day <= date(2027, 12, 31):
            if day.weekday() < 5 and day not in holiday_dates():
                self.days.append(day)
            day += timedelta(days=1)

    def index(self, stamp):
        index = bisect_left(self.days, stamp.date())
        if index >= len(self.days):
            raise ValueError("Simulation exceeds the documented calendar.")
        return index

    def lead(self, start, finish):
        if finish < start or self.days[self.index(finish)] != finish.date():
            raise ValueError("Packing outside the open calendar.")
        return 1 + self.index(finish) - self.index(start)

    def day(self, start, value):
        return self.days[self.index(start) + value - 1]

    def clock(self, stamp):
        index = self.index(stamp)
        opening = datetime.combine(self.days[index], time(9), EPOCH.tzinfo)
        return SHIFT_HOURS * index + min(SHIFT_HOURS, max(0, (stamp - opening).total_seconds() / 3600))

    def instant(self, hours):
        ix, micros = divmod(round(hours * HOUR), SHIFT_HOURS * HOUR)
        return datetime.combine(self.days[ix], time(9), EPOCH.tzinfo) + timedelta(microseconds=micros)

    @staticmethod
    def productive_hours(stage):
        return SHIFT_HOURS - (BREAK_END - BREAK_START) / HOUR - DAILY_SETUP[stage] / 60


CALENDAR = Workdays()


@lru_cache(maxsize=1)
def fitted():
    minutes, model = cycle_durations()
    return reference_profile(), minutes, model


def stream(level, disturbance, rep):
    seed = DESIGN["seed"]
    order_seed = derive(seed, "orders", level, rep)
    factory_seed = derive(seed, "factory", level, disturbance, rep)
    orders = generate(seed=order_seed, load=DESIGN["loads"][level],
                      count=DESIGN["orders"] if rep else DESIGN["history_orders"],
                      warmup_days=DESIGN["warmup_days"], capacity_per_day=DESIGN["nominal_chairs_per_day"])
    # The historic generator indexes weekdays. Skip closed dates without changing
    # any quantity, interarrival time in open hours or matched random stream.
    for order in orders:
        stamp = order["arrival"]
        order["arrival"] = datetime.combine(CALENDAR.days[weekday_index(stamp)], stamp.timetz())
        order["item"] = Item.model_validate(order["item"]).model_dump()
    results = simulate(orders, seed=factory_seed, disturbance=disturbance)
    if set(results) != {o["id"] for o in orders} or len(results) != len(orders):
        raise ValueError("Each order needs exactly one independent outcome.")
    return orders, results, order_seed, factory_seed


def prediction(item, queue, now, *, duration_pct=0, cutters=2):
    """Quote the current deployed model, dropping only its post-quote trace replay."""
    profile, minutes, model = fitted()
    if duration_pct:
        minutes = {key: value * (1 + duration_pct / 100) if key != "drying" else value
                   for key, value in minutes.items()}
    jobs = _jobs([item], queue, now, minutes, 0, profile)
    trials = ForecastTrials(jobs, len(queue), now, profile, stage_cv=model["stage_cv"])
    if cutters != 2:
        # Experimental copies only. Keep the reference validation and choice
        # of simulator intact. Never register a changed profile in the API.
        scenario = reference_profile()
        scenario["stations"]["cutting"]["workers"] = cutters
        trials.config = scenario
    times = [trials.score(i)[0] for i in range(RUNS)]
    _, dates, diagnostics = summarize(times, date.max)
    ordered = sorted(times)
    mean = now + sum((t - now for t in times), timedelta()) / RUNS
    # A mean can land on a weekend. Roll it forward to the next opening day.
    first, last = diagnostics["p80_interval_days"]
    return {"mean": CALENDAR.days[CALENDAR.index(mean)], "p80": dates["p80"],
            "p90": ordered[ceil(.9 * RUNS) - 1].date(), "interval_days": (last - first).days}


def crew(rep, percentage):
    """Balanced integer rosters, exact relative average over 30 replications."""
    if not 1 <= rep <= 30 or percentage not in DESIGN["perturbations_pct"]:
        raise ValueError("Use a planned replication and perturbation.")
    rank = (17 * (rep - 1) + 3) % 30
    changed = rank * 100 < abs(percentage) * 2 * 30
    return 2 + (1 if percentage > 0 else -1) * int(changed)


def variants(item, queue, now, rep, base):
    yield "reference", 0, 2, base
    for pct in DESIGN["perturbations_pct"]:
        yield "active_duration", pct, 2, prediction(item, queue, now, duration_pct=pct)["p80"]
    # At most three distinct rosters. Reuse identical quotes, seeds and snapshots.
    known = {2: base}
    for pct in DESIGN["perturbations_pct"]:
        n = crew(rep, pct)
        if n not in known:
            known[n] = prediction(item, queue, now, cutters=n)["p80"]
        yield "cutting_crew", pct, n, known[n]


def replication(args):
    level, disturbance, rep, history, positions = args
    orders, actuals, order_seed, factory_seed = stream(level, disturbance, rep)
    profile, minutes, _ = fitted()
    book = StaticBook(profile, minutes, calendar=CALENDAR)
    active, rows, inputs, stresses = [], [], [], []
    scenario = f"{level}_{disturbance}"
    counts = Counter()
    position = 0
    for order in orders:
        oid, item, now = order["id"], order["item"], order["arrival"]
        start = perf_counter()
        nominal = book.quote(now, item)
        b2_seconds = perf_counter() - start
        if not order["warmup"]:
            position += 1
            counts.update(actuals[oid]["counts"])
        if not order["warmup"] and position in positions:
            start = perf_counter()
            historic = b1(history, DESIGN["b1_buffer"])
            b1_seconds = perf_counter() - start
            start = perf_counter()
            queue, pending = [], []
            for old in active:
                visible = observations(old["item"], actuals[old["id"]]["units"], now)
                if visible is not None:
                    queue.append(visible)
                    pending.append(old)
            active = pending
            pred = prediction(item, queue, now)
            twin_seconds = perf_counter() - start
            stress = list(variants(item, queue, now, rep, pred["p80"])) if position == DESIGN["sensitivity_position"] else []
            # Label joined only after the methods and all variants have quoted.
            packed = actuals[oid]["finish"]
            actual = CALENDAR.lead(now, packed)
            common = dict(scenario=scenario, replication=rep, order_id=oid, position=position)
            inputs.append(dict(**common, accepted=now.isoformat(), queued_orders=len(queue),
                               item=json.dumps(item, sort_keys=True, separators=(",", ":")),
                               actual_date=packed.date(), **pred))
            for method, value, seconds in (("twin", 1 + bisect_left(CALENDAR.days, pred["p80"]) - CALENDAR.index(now), twin_seconds),
                                           ("B1", historic, b1_seconds), ("B2", nominal, b2_seconds)):
                stamp = CALENDAR.day(now, value)
                rows.append(dict(**common, method=method, actual=actual, predicted=value,
                                 actual_date=packed.date(), predicted_date=stamp,
                                 error=value-actual, on_time=int(actual <= value), seconds=seconds))
            for factor, pct, cutters, stamp in stress:
                stresses.append(dict(**common, factor=factor, change_pct=pct, cutters=cutters,
                                     actual_date=packed.date(), predicted_date=stamp))
        active.append(order)
    if position != DESIGN["orders"] or len(inputs) != len(positions):
        raise RuntimeError("Sample does not match the predeclared design.")
    audit = dict(scenario=scenario, replication=rep, order_seed=order_seed,
                 factory_seed=factory_seed, warmup=len(orders)-position, eligible=position,
                 evaluated=len(inputs), events=json.dumps(dict(counts), sort_keys=True))
    return rows, inputs, audit, stresses


def score_calendar(cases, key):
    errors = [(r[key] - r["actual_date"]).days for r in cases]
    return dict(orders=len(errors), mae_calendar_days=fmean(map(abs, errors)),
                mean_days_late=-fmean(errors), on_time_share=fmean(e >= 0 for e in errors))


def reports(inputs, stresses):
    for scenario in sorted({r["scenario"] for r in inputs}):
        cases = [r for r in inputs if r["scenario"] == scenario]
        for policy in ("mean", "p80", "p90"):
            stats = score_calendar(cases, policy)
            target = {"p80": .8, "p90": .9}.get(policy)
            yield "coverage", dict(scenario=scenario, policy=policy, **stats,
                                   coverage_minus_target=stats["on_time_share"] - target if target else None)
        sample = [r for r in stresses if r["scenario"] == scenario]
        base = [r for r in sample if r["factor"] == "reference"]
        baseline = score_calendar(base, "predicted_date")
        outcomes = {(r["replication"], r["order_id"], r["actual_date"]) for r in base}
        for factor, pct in sorted({(r["factor"], r["change_pct"]) for r in sample}):
            same = [r for r in sample if r["factor"] == factor and r["change_pct"] == pct]
            if {(r["replication"], r["order_id"], r["actual_date"]) for r in same} != outcomes or len(same) != len(base):
                raise ValueError("Sensitivity cases changed between settings.")
            stats = score_calendar(same, "predicted_date")
            yield "sensitivity", dict(scenario=scenario, factor=factor, change_pct=pct,
                                      mean_cutters=fmean(r["cutters"] for r in same), **stats,
                                      delta_mae=stats["mae_calendar_days"] - baseline["mae_calendar_days"],
                                      delta_on_time_share=stats["on_time_share"] - baseline["on_time_share"])


def run(output, workers, mode):
    from .metrics import evaluate
    if workers < 1 or RUNS != DESIGN["trials"]:
        raise ValueError("Check worker count and trial count.")
    if output.exists() and any(output.iterdir()):
        raise FileExistsError("Choose an empty directory to preserve prior evidence.")
    output.mkdir(exist_ok=True, parents=True)
    profile, minutes, model = fitted()
    positions = {"full": list(range(1, DESIGN["orders"] + 1)),
                 "sample": DESIGN["sample_positions"], "smoke": [DESIGN["sensitivity_position"]]}[mode]
    replications = 1 if mode == "smoke" else DESIGN["replications"]
    run_info = dict(design=DESIGN, mode=mode, positions=positions, replications=replications,
                    synthetic_evaluation=True, training=False, profile_digest=profile["profile_digest"],
                    model_sha256=model["model_sha256"], equipment_sha256=equipment_durations()[2]["model_sha256"],
                    fitted_minutes=minutes, seed_scheme="sha256-json-v1", trial_seed=SEED,
                    emulator="emulator.independent", forecast="app.forecast_runs.ForecastTrials",
                    emulator_sha256=sha256((ROOT / "emulator/independent.py").read_bytes()).hexdigest(),
                    inputs_sha256=sha256((ROOT / "emulator/upc_chairs.json").read_bytes()).hexdigest())
    (output / "run.json").write_text(json.dumps(run_info, indent=2) + "\n", encoding="utf8")
    tasks, records = [], []
    for level in DESIGN["loads"]:
        for disturbance in DESIGN["disturbances"]:
            scenario = f"{level}_{disturbance}"
            orders, outcomes, _, _ = stream(level, disturbance, 0)
            sample = [(o["id"], CALENDAR.lead(o["arrival"], outcomes[o["id"]]["finish"]))
                      for o in orders if not o["warmup"]]
            for oid, duration in sample:
                records.append(dict(scenario=scenario, order_id=oid, actual=duration))
            for rep in range(1, 1 + replications):
                tasks.append((level, disturbance, rep, [d for _, d in sample], positions))
    table(output, "history.csv", records)
    rows, inputs, audits, stresses = [], [], [], []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for number, (values, orders, audit, stress) in enumerate(pool.map(replication, tasks), start=1):
            rows.extend(values)
            inputs.extend(orders)
            audits.append(audit)
            stresses.extend(stress)
            if number % 6 == 0:
                print(f"Completed {number}/{len(tasks)} replications", flush=True)
    table(output, "inputs.csv", inputs)
    table(output, "streams.csv", audits)
    table(output, "orders.csv", rows, [key for key in rows[0] if key != "seconds"])
    table(output, "order_timing.csv", rows, ["scenario", "replication", "order_id", "method", "seconds"])
    table(output, "sensitivity_cases.csv", stresses)
    summaries = list(reports(inputs, stresses))
    for output_name in ("sensitivity", "coverage"):
        table(output, f"{output_name}.csv", [row for name, row in summaries if name == output_name])
    # Keep the pre-existing protocol gate. A 6 x 30 sampled evaluation computes
    # all 24 exploratory tests but cannot decide the 36,000-order hypotheses.
    return evaluate(rows, output, seed=DESIGN["seed"], protocol_complete=mode == "full")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--mode", choices=("smoke", "sample", "full"), default="sample")
    args = parser.parse_args()
    print(json.dumps(run(args.output, args.workers, args.mode), indent=2))


if __name__ == "__main__":
    main()
