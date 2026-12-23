"""Run from the repository root with python -m experiments.runner --output results/run1."""
import argparse
import csv
import hashlib
import json
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from statistics import fmean
from time import perf_counter

from .baselines import StaticBook, b1
from .generator import EPOCH, generate, work_instant

ROOT = Path(__file__).resolve().parents[1]
DESIGN = Path(__file__).with_name("design.json")
sys.path.insert(0, str(ROOT / "backend"))


def derive(seed, *keys):
    """Stable domain-separated streams, independent of worker count and hash salt."""
    encoded = json.dumps([seed, *keys], separators=(",", ":")).encode()
    return int.from_bytes(hashlib.sha256(encoded).digest()[:8], "big")


def weekday_index(stamp):
    day = stamp.astimezone(EPOCH.tzinfo).date()
    weeks, offset = divmod((day - EPOCH.date()).days, 7)
    if offset > 4:
        raise ValueError("An arrival or final packing event fell outside a working day.")
    return weeks * 5 + offset


def lead(arrival, finish):
    if finish < arrival:
        raise ValueError("Packing cannot precede acceptance.")
    return 1 + weekday_index(finish) - weekday_index(arrival)


def completion_date(arrival, duration):
    return work_instant(8 * (weekday_index(arrival) + duration - 1)).date().isoformat()


@lru_cache(maxsize=1)
def calibration():
    # The fitted model has the same seven input pairs for every order. As in
    # the showroom, construction and coating rules are applied per item later.
    from app.ml_duration import learned_durations
    from app.reference_profile import reference_profile

    minutes, info = learned_durations()
    return reference_profile(), minutes, info["model_sha256"]


def stream(config, level, disturbance, replication):
    from emulator.factory import simulate

    history = replication == 0
    seed = config["seed"]
    order_seed = derive(seed, "orders", level, replication)
    factory_seed = derive(seed, "plant", level, disturbance, replication)
    orders = generate(
        seed=order_seed, load=config["loads"][level], count=config["history_orders" if history else "orders"],
        warmup_days=config["warmup_days"], capacity_per_day=config["nominal_chairs_per_day"],
    )
    actuals = simulate(orders, seed=factory_seed, disturbance=disturbance)
    if set(actuals) != {o["id"] for o in orders} or len(actuals) != len(orders):
        raise ValueError("Each order must have exactly one emulator result.")
    return orders, actuals, order_seed, factory_seed


def observations(item, units, as_of):
    """Expose only events already observed at quote time, at manager granularity.

    A stage is complete once all units have finished it. For a batch already
    in external holding, derive its earliest release from observed tunnel exits.
    No future repair, packing, material receipt or completion time is forwarded.
    """
    if len(units) != item["quantity"]:
        raise ValueError("Missing physical unit in the emulator trace.")
    done = Counter()
    exits = []
    for unit in units:
        finished = set()
        for event in unit:
            if event["finish"] <= as_of:
                finished.add(event["stage"])
            # Either technology can supply a previously observed start of hold.
            origin = event.get("tunnel_finish") or event.get("air_dry_start")
            if origin is not None and origin <= as_of:
                exits.append(origin)
        done.update(finished)
    stages = [s for s, number in done.items() if number == len(units)]
    if "packing" in stages:
        return None
    state = dict(item, _completed_stages=stages)
    if "drying" not in stages and len(exits) == len(units):
        release = max(exits) + timedelta(hours=max(24, item["coating_min_drying_hours"]))
        state.update(_active_stage="drying", _active_stage_not_before=release.isoformat())
    return [state]


def forecast(item, queue, now):
    """Call the deployed finite-resource scheduling path with an explicit profile."""
    from app.estimation import _schedule
    profile, minutes, _ = calibration()
    finish, _, _, _ = _schedule([item], queue, now, minutes, 0, profile)
    return lead(now, finish)


def history_sample(config, level, disturbance):
    orders, results, _, _ = stream(config, level, disturbance, 0)
    return [(o["id"], lead(o["arrival"], results[o["id"]]["finish"]))
            for o in orders if not o["warmup"]]


def one_replication(task):
    from app.schemas import Item

    config, level, disturbance, replica, history = task
    orders, actuals, order_seed, factory_seed = stream(config, level, disturbance, replica)
    profile, minutes, _ = calibration()
    book = StaticBook(profile, minutes)
    active, rows, inputs = [], [], []
    scenario = f"{level}_{disturbance}"
    counts = Counter()
    for order in orders:
        oid, now = order["id"], order["arrival"]
        item = Item.model_validate(order["item"]).model_dump()
        start = perf_counter()
        nominal = book.quote(now, item)
        b2_seconds = perf_counter() - start
        if not order["warmup"]:
            start = perf_counter()
            historic = b1(history, config["b1_buffer"])
            b1_seconds = perf_counter() - start
            start = perf_counter()
            # Filter previously accepted orders before exposing any state.
            queue, pending = [], []
            for old in active:
                visible = observations(old["item"], actuals[old["id"]]["units"], now)
                if visible is not None:
                    queue.append(visible)
                    pending.append(old)
            active = pending
            predicted = forecast(item, queue, now)
            twin_seconds = perf_counter() - start
            # Evaluation labels are joined only after all three quotes are fixed.
            packed = actuals[oid]["finish"]
            actual = lead(now, packed)
            counts.update(actuals[oid]["counts"])
            common = dict(scenario=scenario, replication=replica, order_id=oid)
            inputs.append(dict(**common, accepted=now.isoformat(), queued_orders=len(queue),
                               item=json.dumps(item, sort_keys=True, separators=(",", ":"))))
            for method, value, seconds in (("twin", predicted, twin_seconds),
                                           ("B1", historic, b1_seconds), ("B2", nominal, b2_seconds)):
                rows.append(dict(**common, method=method, actual=actual, predicted=value,
                                 actual_date=packed.date().isoformat(), predicted_date=completion_date(now, value),
                                 error=value-actual, on_time=int(actual <= value), seconds=seconds))
        active.append(order)
    audit = dict(scenario=scenario, replication=replica, order_seed=order_seed,
                 factory_seed=factory_seed, warmup=len(orders)-len(inputs), evaluated=len(inputs),
                 units=sum(o["item"]["quantity"] for o in orders if not o["warmup"]),
                 events=json.dumps(dict(counts), sort_keys=True))
    return rows, inputs, audit


def table(output, name, rows, columns=None):
    with (output / name).open("w", newline="", encoding="utf8") as file:
        writer = csv.DictWriter(file, fieldnames=columns or list(rows[0]), extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def sensitivity(config, histories, rows):
    for scenario, sample in histories.items():
        actuals = [r["actual"] for r in rows if r["scenario"] == scenario and r["method"] == "B1"]
        for buffer in config["b1_sensitivity"]:
            value = b1([duration for _, duration in sample], buffer)
            yield dict(scenario=scenario, buffer=buffer, predicted=value,
                       mae=fmean(abs(value-a) for a in actuals), on_time_share=fmean(a <= value for a in actuals))


def run(output, *, workers, quick=False):
    from .metrics import evaluate

    config = json.loads(DESIGN.read_text(encoding="utf8"))
    if quick:
        config.update(replications=2, orders=8, warmup_days=2, history_orders=12)
    if workers < 1:
        raise ValueError("Workers must be positive.")
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Use an empty output folder to preserve earlier results: {output}")
    output.mkdir(parents=True, exist_ok=True)
    profile, minutes, model_hash = calibration()
    run_info = dict(design=config, quick=quick, synthetic_evaluation=True, training=False,
                    profile_digest=profile["profile_digest"], model_sha256=model_hash,
                    fitted_minutes=minutes, seed_scheme="sha256-json-v1")
    (output / "run.json").write_text(json.dumps(run_info, indent=2) + "\n", encoding="utf8")
    histories, tasks, records = {}, [], []
    for level in config["loads"]:
        for disturbance in config["disturbances"]:
            scenario = f"{level}_{disturbance}"
            sample = history_sample(config, level, disturbance)
            histories[scenario] = sample
            for oid, duration in sample:
                records.append(dict(scenario=scenario, order_id=oid, actual=duration))
            for replica in range(1, 1 + config["replications"]):
                tasks.append((config, level, disturbance, replica, [duration for _, duration in sample]))
    table(output, "history.csv", records)
    rows, inputs, audits = [], [], []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for number, (values, orders, audit) in enumerate(pool.map(one_replication, tasks), start=1):
            rows.extend(values)
            inputs.extend(orders)
            audits.append(audit)
            if number % 6 == 0:
                print(f"Completed {number}/{len(tasks)} replications", flush=True)
    table(output, "inputs.csv", inputs)
    table(output, "streams.csv", audits)
    table(output, "orders.csv", rows, [key for key in rows[0] if key != "seconds"])
    table(output, "order_timing.csv", rows, ["scenario", "replication", "order_id", "method", "seconds"])
    table(output, "b1_sensitivity.csv", list(sensitivity(config, histories, rows)))
    protocol = (not quick and config["warmup_days"] == 20 and config["history_orders"] == 100
                and config["loads"] == {"low": .7, "medium": .85, "high": .95}
                and config["b1_buffer"] == .2 and config["replications"] == 30
                and config["orders"] == 200 and len(tasks) == 180)
    decisions = evaluate(rows, output, seed=config["seed"], protocol_complete=protocol)
    if protocol and not decisions["full_design"]:
        raise RuntimeError("The final run is incomplete.")
    return decisions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--quick", action="store_true", help="Smoke test only, no hypothesis decisions")
    parser.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    args = parser.parse_args()
    try:
        result = run(args.output, workers=args.workers, quick=args.quick)
    except (ValueError, FileExistsError, ModuleNotFoundError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
