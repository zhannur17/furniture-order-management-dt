"""Replay an archived v4 evaluation without using the order DB or changing evidence."""
import argparse
from collections import Counter
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .audit import _index, _require
from .baselines import StaticBook, b1
from .metrics import METHODS, evaluate
from .v4 import (CALENDAR, DESIGN, ROOT, SEED, crew, equipment_durations, fitted,
                 observations, prediction, reports, stream, table)


def verify(source):
    meta = json.loads((source / "run.json").read_text(encoding="utf8"))
    profile, minutes, model = fitted()
    mode = meta["mode"]
    positions = {"full": list(range(1, 201)), "sample": DESIGN["sample_positions"],
                 "smoke": [DESIGN["sensitivity_position"]]}[mode]
    reps = 1 if mode == "smoke" else DESIGN["replications"]
    _require(meta["design"] == DESIGN and meta["positions"] == positions and meta["replications"] == reps
             and meta["training"] is False and meta["synthetic_evaluation"] is True
             and meta["trial_seed"] == SEED, "Design mismatch")
    _require(meta["profile_digest"] == profile["profile_digest"]
             and meta["model_sha256"] == model["model_sha256"]
             and meta["equipment_sha256"] == equipment_durations()[2]["model_sha256"],
             "Model or reference profile mismatch")
    for key, file in (("inputs_sha256", "upc_chairs.json"), ("emulator_sha256", "independent.py")):
        raw = (ROOT / "emulator" / file).read_bytes()
        _require(meta[key] in {sha256(raw).hexdigest(), sha256(raw.replace(b"\r\n", b"\n")).hexdigest()},
                 "Emulator source mismatch: " + file)
    dimensions = ("scenario", "replication", "order_id")
    methods = dimensions + ("method",)
    streams = _index(source / "streams.csv", dimensions[:2])
    history = _index(source / "history.csv", ("scenario", "order_id"))
    history_ids = {key[1] for key in history}
    cases = _index(source / "inputs.csv", dimensions)
    orders = _index(source / "orders.csv", methods)
    timing = _index(source / "order_timing.csv", methods)
    stress = _index(source / "sensitivity_cases.csv", dimensions + ("factor", "change_pct"))
    predictions, scored, controls = [], [], []
    verified_twin = 0
    for load in DESIGN["loads"]:
        for disturbance in DESIGN["disturbances"]:
            scenario = f"{load}_{disturbance}"
            historic = []
            for rep in range(reps + 1):
                seq, plant, order_seed, factory_seed = stream(load, disturbance, rep)
                if not rep:
                    for order in seq:
                        if not order["warmup"]:
                            oid = order["id"]
                            lead = CALENDAR.lead(order["arrival"], plant[oid]["finish"])
                            _require(int(history.pop((scenario, oid))["actual"]) == lead, "Invalid B1 sample")
                            historic.append(lead)
                    continue
                snapshot = streams.pop((scenario, str(rep)))
                for k, v in [("order_seed", order_seed), ("factory_seed", factory_seed),
                             ("evaluated", len(positions)), ("eligible", DESIGN["orders"]),
                             ("warmup", len(seq) - DESIGN["orders"])]:
                    _require(int(snapshot[k]) == v, "Stream mismatch: " + k)
                book = StaticBook(profile, minutes, calendar=CALENDAR)
                counts = Counter()
                position = 0
                for idx, order in enumerate(seq):
                    oid, now, item = order["id"], order["arrival"], order["item"]
                    static = book.quote(now, item)
                    if order["warmup"]:
                        continue
                    counts.update(plant[oid]["counts"])
                    position += 1
                    if position not in positions:
                        continue
                    key = (scenario, str(rep), oid)
                    case = cases.pop(key)
                    accepted = [o for o in seq[:idx] if plant[o["id"]]["finish"] > now]
                    packed = plant[oid]["finish"]
                    actual = CALENDAR.lead(now, packed)
                    _require(oid not in history_ids and case["accepted"] == now.isoformat()
                             and json.loads(case["item"]) == item and int(case["position"]) == position
                             and int(case["queued_orders"]) == len(accepted)
                             and case["actual_date"] == packed.date().isoformat(), "Input or label mismatch")
                    if rep == 1 and position == positions[0]:
                        queue = [observations(o["item"], plant[o["id"]]["units"], now) for o in accepted]
                        quote = prediction(item, queue, now)
                        _require(all(str(value) == case[k] for k, value in quote.items()), "Replay mismatch")
                        verified_twin += 1
                    for field in ("mean", "p80", "p90", "actual_date"):
                        case[field] = date.fromisoformat(case[field])
                        _require(case[field] in CALENDAR.days and case[field] >= now.date(), "Invalid calendar date")
                    _require(case["p90"] >= case["p80"], "Invalid quantiles")
                    predictions.append(case)
                    for method in METHODS:
                        row = orders.pop((*key, method))
                        duration = int(row["predicted"])
                        target = CALENDAR.day(now, duration)
                        expected = {"B1": CALENDAR.day(now, b1(historic, DESIGN["b1_buffer"])),
                                    "B2": CALENDAR.day(now, static), "twin": case["p80"]}[method]
                        _require(target == expected and row["predicted_date"] == expected.isoformat()
                                 and int(row["position"]) == position and int(row["actual"]) == actual
                                 and row["actual_date"] == packed.date().isoformat()
                                 and int(row["error"]) == duration - actual
                                 and int(row["on_time"]) == int(duration >= actual), f"Broken pair {key}")
                        seconds = float(timing.pop((*key, method))["seconds"])
                        scored.append(dict(scenario=scenario, replication=rep, order_id=oid,
                                           method=method, actual=actual, predicted=duration, seconds=seconds))
                    if position == DESIGN["sensitivity_position"]:
                        for factor in ("reference", "active_duration", "cutting_crew"):
                            for pct in ([0] if factor == "reference" else DESIGN["perturbations_pct"]):
                                s = stress.pop((*key, factor, str(pct)))
                                cutters = crew(rep, pct) if factor == "cutting_crew" else 2
                                _require(s["actual_date"] == case["actual_date"].isoformat()
                                         and int(s["position"]) == position and int(s["cutters"]) == cutters,
                                         "Sensitivity inputs changed")
                                if factor != "active_duration" and cutters == 2:
                                    _require(s["predicted_date"] == case["p80"].isoformat(), "Control changed")
                                controls.append({**s, "change_pct": pct, "cutters": cutters,
                                                 "actual_date": case["actual_date"],
                                                 "predicted_date": date.fromisoformat(s["predicted_date"])})
                _require(dict(counts) == json.loads(snapshot["events"]), "Incorrect event counts")
    _require(not any((streams, cases, history, orders, stress, timing)), "Unexpected extra observations")
    with TemporaryDirectory() as folder:
        dest = Path(folder)
        evaluate(scored, dest, seed=DESIGN["seed"], protocol_complete=mode == "full")
        summaries = list(reports(predictions, controls))
        for output_name in ("sensitivity", "coverage"):
            table(dest, f"{output_name}.csv", [r for name, r in summaries if name == output_name])
        for path in dest.iterdir():
            _require(path.read_text(encoding="utf8") == (source / path.name).read_text(encoding="utf8"),
                     "Summary mismatch: " + path.name)
    return dict(mode=mode, paired_orders=len(predictions), forecasts=len(scored),
                sensitivity_rows=len(controls), twin_spot_replays=verified_twin,
                recalculated_statistics=True, emulator_labels_replayed=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    print(json.dumps(verify(parser.parse_args().source), indent=2))
