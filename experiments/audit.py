"""Verify a saved synthetic study without changing its files.

Use python -m experiments.audit RESULTS [--tables NEW_DIRECTORY].
The rate is the pooled quantity offered after warm-up divided by the elapsed
weekday shifts through each last arrival, including fractional shifts. Backlog
counts earlier orders unfinished just before accepting that last order.
"""

import argparse
import csv
import json
import shutil
from collections import defaultdict
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory

import numpy as np

from .baselines import b1
from .generator import EPOCH, SHIFT_HOURS
from .metrics import METHODS, evaluate
from .runner import DESIGN, sensitivity, stream, table


def _require(condition, description):
    if not condition:
        raise ValueError(description)


def _read(path):
    with path.open(encoding="utf-8", newline="") as stream_file:
        yield from csv.DictReader(stream_file)


def _index(path, columns):
    indexed = {}
    for row in _read(path):
        key = tuple(row[name] for name in columns)
        _require(key not in indexed, f"Duplicate in {path.name} for {key}")
        indexed[key] = row
    return indexed


def _working_days(arrival, finish):
    """Cross-check inclusive working-day lead times with an independent calendar."""
    start = arrival.date().isoformat()
    _require(np.is_busday(finish) and finish >= start, f"Invalid completion date {finish}")
    return int(np.busday_count(start, finish)) + 1


def _audit_streams(source, design):
    streams = _index(source / "streams.csv", ("scenario", "replication"))
    inputs = _index(source / "inputs.csv", ("scenario", "replication", "order_id"))
    history = _index(source / "history.csv", ("scenario", "order_id"))
    history_ids = {oid for _, oid in history}
    _require(all(oid not in history_ids for _, _, oid in inputs), "B1 history overlaps evaluation.")
    histories, outcomes, rates = {}, {}, {}
    for level in design["loads"]:
        for setting in design["disturbances"]:
            scenario = f"{level}_{setting}"
            histories[scenario] = []
            total_units, total_days, backlogs = 0, 0.0, []
            for rep in range(design["replications"] + 1):
                orders, actual, order_seed, factory_seed = stream(design, level, setting, rep)
                evaluated = [o for o in orders if not o["warmup"]]
                if not rep:
                    for order in evaluated:
                        oid = order["id"]
                        lead = _working_days(order["arrival"], actual[oid]["finish"].date().isoformat())
                        _require(int(history.pop((scenario, oid))["actual"]) == lead,
                                 f"B1 history mismatch for {scenario}/{oid}")
                        histories[scenario].append((oid, lead))
                    continue

                pair = (scenario, str(rep))
                record = streams.pop(pair)
                units = sum(o["item"]["quantity"] for o in evaluated)
                for label, value in (("order_seed", order_seed), ("factory_seed", factory_seed),
                                     ("warmup", len(orders) - len(evaluated)),
                                     ("evaluated", design["orders"]), ("units", units)):
                    _require(int(record[label]) == value, f"Incorrect {label} for {pair}")
                # The order seed and generated inputs are shared by normal/high.
                # Only the disturbance seed and resulting production state differ.
                finishes = sorted(outcome["finish"] for outcome in actual.values())
                packed = 0
                events = defaultdict(int)
                for index, order in enumerate(evaluated, start=len(orders) - len(evaluated)):
                    oid, now = order["id"], order["arrival"]
                    key = (*pair, oid)
                    saved = inputs.pop(key)
                    _require(saved["accepted"] == now.isoformat() and
                             json.loads(saved["item"]) == order["item"], f"Input mismatch for {key}")
                    while packed < len(finishes) and finishes[packed] <= now:
                        packed += 1
                    queue = int(saved["queued_orders"])
                    _require(queue == index - packed, f"Unfinished order count differs for {key}")
                    outcomes[key] = (now, actual[oid]["finish"].date().isoformat())
                    for event, count in actual[oid]["counts"].items():
                        events[event] += count
                _require(json.loads(record["events"]) == events, f"Event count mismatch for {pair}")
                last = evaluated[-1]["arrival"]
                opening = last.replace(hour=9, minute=0, second=0, microsecond=0)
                shifts = int(np.busday_count(EPOCH.date(), last.date())) - design["warmup_days"]
                total_days += shifts + (last - opening).total_seconds() / (3600 * SHIFT_HOURS)
                total_units += units
                backlogs.append(queue)

            _require(total_days > 0, f"The observation window for {scenario} has zero length.")
            rates[scenario] = {
                "evaluated_chairs": total_units,
                "offered_chairs_per_workday": total_units / total_days,
                "mean_unfinished_before_last_arrival": fmean(backlogs),
                "max_unfinished_before_last_arrival": max(backlogs),
            }
    _require(not streams and not inputs and not history, "Unexpected stream, input or history rows.")
    return histories, outcomes, rates


def _audit_quotes(source, design, histories, outcomes):
    keys = ("scenario", "replication", "order_id", "method")
    times = _index(source / "order_timing.csv", keys)
    historical = {s: b1([days for _, days in values], design["b1_buffer"])
                  for s, values in histories.items()}
    static, rows = {}, []
    for record in _read(source / "orders.csv"):
        scenario, rep, oid, method = key = tuple(record[col] for col in keys)
        now, actual_date = outcomes[scenario, rep, oid]
        actual, predicted = int(record["actual"]), int(record["predicted"])
        _require(record["actual_date"] == actual_date and actual == _working_days(now, actual_date),
                 f"Emulator outcome mismatch for {key}")
        _require(predicted == _working_days(now, record["predicted_date"]),
                 f"Predicted date mismatch for {key}")
        _require(int(record["error"]) == predicted - actual and
                 int(record["on_time"]) == int(actual <= predicted), f"Score mismatch for {key}")
        if method == "B1":
            _require(predicted == historical[scenario], f"B1 mismatch for {key}")
        elif method == "B2":
            paired_id = (scenario.split("_")[0], rep, oid)
            _require(static.setdefault(paired_id, predicted) == predicted,
                     f"Static capacity quote changed with disturbance for {key}")
        rows.append(dict(scenario=scenario, replication=int(rep), order_id=oid,
                         method=method, actual=actual, predicted=predicted,
                         seconds=float(times.pop(key)["seconds"])))
    _require(not times and len(rows) == len(outcomes) * len(METHODS),
             "Unexpected timing rows or missing quotes.")
    return rows


def audit(source: Path, tables: Path | None = None):
    """Replay inputs and outcomes, then recompute summaries from recorded quotes."""
    metadata = json.loads((source / "run.json").read_text(encoding="utf-8"))
    design = json.loads(DESIGN.read_text(encoding="utf-8"))
    quick = metadata["quick"]
    _require(type(quick) is bool and metadata["synthetic_evaluation"] is True and
             metadata["training"] is False, "Unexpected evaluation metadata.")
    if quick:
        design.update(replications=2, orders=8, warmup_days=2, history_orders=12)
    _require(metadata["design"] == design, "The saved design differs from the study protocol.")
    if tables is not None:
        _require(not tables.exists() and not tables.resolve().is_relative_to(source.resolve()),
                 "Choose a new tables directory outside the saved results.")
    histories, outcomes, rates = _audit_streams(source, design)
    rows = _audit_quotes(source, design, histories, outcomes)
    with TemporaryDirectory() as temporary:
        replay = Path(temporary)
        decisions = evaluate(rows, replay, seed=design["seed"], protocol_complete=not quick)
        _require(decisions["full_design"] == (not quick), "Unexpected decision status.")
        table(replay, "b1_sensitivity.csv", list(sensitivity(design, histories, rows)))
        for regenerated in replay.iterdir():
            original = source / regenerated.name
            _require(regenerated.read_text(encoding="utf-8") == original.read_text(encoding="utf-8"),
                     f"Recomputed {original.name} differs from the saved results.")
        if tables is not None:
            shutil.copytree(replay, tables)
    return {
        "status": "passed", "full_design": decisions["full_design"], "scenarios": len(rates),
        "replications_per_scenario": design["replications"],
        "history_orders": sum(map(len, histories.values())),
        "evaluated_orders": len(outcomes), "paired_quotes": len(rows), "demand": rates,
        "scope": "Generated inputs, independent emulator replay, B1, B2 pairing and exported metrics.",
        "limits": "Uses recorded twin quotes and timings. No field validation or latency remeasurement.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results_dir", type=Path)
    parser.add_argument("--tables", type=Path, help="Write verified tables to a new directory")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.results_dir, args.tables), indent=2))
    except (ValueError, KeyError, OSError, TypeError, csv.Error) as exc:
        parser.error(f"Study audit failed: {exc}")


if __name__ == "__main__":
    main()
