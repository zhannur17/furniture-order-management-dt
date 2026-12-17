"""Build DIP-24 synthetic ML splits from independent factory streams."""

import argparse
import csv
import hashlib
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from emulator.factory import PARAMETERS, simulate

from .generator import generate
from .runner import DESIGN, ROOT, calibration, derive, forecast, lead, observations


NAMESPACE = "DIP-24-chair-streams-v1"
SPLITS = {"train": 14, "validation": 3, "test": 3}
SAMPLE_SIZE = 125
WARMUP = 20
TARGET = "lead_workdays"
STATIONS = PARAMETERS["stations"]
WORKERS = 1 + sum(s["workers"] for s in STATIONS.values())
MACHINES = 1 + sum(len(s["devices"]) for s in STATIONS.values())
FEATURES = (
    "weekday", "shift_second", "width_mm", "height_mm", "depth_mm",
    "quantity", "armrests", "slatted", "painted", "hold_hours", "component_count",
    "open_orders", "open_units", "ready_queue_units", "in_service_units",
    "holding_units", "material_wait_orders", "material_wait_units", "oldest_material_wait_hours",
    "busy_workers", "available_workers", "busy_machines", "available_machines",
    "machine_occupancy", "simpy_lead_days",
)


def plan(config):
    """Give each split independent arrival, product and factory streams."""
    reserved = set()
    for level in config["loads"]:
        for i in range(config["replications"] + 1):  # including separate B1 history
            reserved.add(derive(config["seed"], "orders", level, i))
            for stress in config["disturbances"]:
                reserved.add(derive(config["seed"], "plant", level, stress, i))
    tasks = []
    for level, load in config["loads"].items():
        for stress in config["disturbances"]:
            for split, streams in SPLITS.items():
                for i in range(streams):
                    group = f"{level}_{stress}-{split}-{i + 1:02d}"
                    seeds = [derive(config["seed"], NAMESPACE, group, role)
                             for role in ("arrivals", "factory")]
                    if seeds[0] == seeds[1] or reserved.intersection(seeds):
                        raise ValueError("A dataset stream overlaps another random stream.")
                    reserved.update(seeds)
                    tasks.append(dict(group=group, scenario=f"{level}_{stress}", split=split,
                                      load=load, disturbance=stress, order_seed=seeds[0],
                                      factory_seed=seeds[1], capacity=config["nominal_chairs_per_day"]))
    if len(tasks) != 120 or len({t["group"] for t in tasks}) != len(tasks):
        raise ValueError("Expected 120 unique groups in the six-scenario design.")
    return tasks


def snapshot(active, actuals, now):
    """Read observations about earlier orders only, immediately before acceptance."""
    pending, queue = [], []
    workers, machines = set(), set()
    waiting = in_service = holding = late_orders = late_units = 0
    oldest = 0.0
    for old in active:
        record = actuals[old["id"]]
        state = observations(old["item"], record["units"], now)
        if state is None:
            continue
        pending.append(old)
        queue.append(state)
        # Only the fact of non-receipt is observable. Never read the remaining delay.
        if record["material_ready"] > now:
            late_orders += 1
            late_units += old["item"]["quantity"]
            oldest = max(oldest, (now - old["arrival"]).total_seconds() / 3600)
            continue
        for unit in record["units"]:
            for event in unit:
                if event["start"] > now:
                    waiting += 1
                    break
                if event["finish"] <= now:
                    continue
                if "tunnel_finish" in event and event["tunnel_finish"] <= now:
                    holding += 1
                else:
                    in_service += 1
                    workers.add(event["worker"])
                    if event["machine"]:
                        machines.add(event["machine"])
                break

    # Setup closes every lane of its station. A job paused overnight can
    # still own a lane, so count the union when calculating availability.
    shift_seconds = (now.hour - 9) * 3600 + now.minute * 60 + now.second
    setup_workers, setup_machines = set(), set()
    for stage, spec in STATIONS.items():
        if shift_seconds < 60 * spec["setup_minutes_daily"]:
            setup_workers.update(f"{stage}-{i + 1}" for i in range(spec["workers"]))
            setup_machines.update(d["id"] for d in spec["devices"])
    values = dict(
        weekday=now.weekday(), shift_second=shift_seconds, open_orders=len(queue),
        open_units=waiting + in_service + holding + late_units, ready_queue_units=waiting,
        in_service_units=in_service, holding_units=holding, material_wait_orders=late_orders,
        material_wait_units=late_units, oldest_material_wait_hours=round(oldest, 9),
        busy_workers=len(workers), available_workers=WORKERS - len(workers | setup_workers),
        busy_machines=len(machines), available_machines=MACHINES - len(machines | setup_machines),
        machine_occupancy=round(len(machines) / MACHINES, 9),
    )
    return pending, queue, values


def validate(row):
    if set(row) != set(FEATURES) | {TARGET}:
        raise ValueError("Missing or unapproved feature or target column.")
    for key, value in row.items():
        if (type(value) not in (int, float) or not math.isfinite(value) or value < 0
                or (key not in ("machine_occupancy", "oldest_material_wait_hours")
                    and type(value) is not int)):
            raise ValueError(f"Invalid value for {key}.")
    for key, valid in (
        ("width_mm", range(400, 601, 25)), ("depth_mm", range(400, 601, 25)),
        ("height_mm", range(750, 1101, 25)), ("weekday", range(5)),
        ("shift_second", range(8 * 3600)), ("quantity", range(1, 7)),
        ("armrests", (0, 1)), ("slatted", (0, 1)), ("painted", (0, 1)),
        ("hold_hours", (24, 48) if row["painted"] else (0,)),
    ):
        if row[key] not in valid:
            raise ValueError(f"Out-of-scope value for {key}.")
    if not (
        row[TARGET] >= 1 and row["simpy_lead_days"] >= 1
        and row["component_count"] == row["quantity"] * (8 + 2 * row["armrests"] + 4 * row["slatted"])
        and row["open_orders"] <= row["open_units"] <= 6 * row["open_orders"]
        and row["open_units"] == sum(row[k] for k in
            ("ready_queue_units", "in_service_units", "holding_units", "material_wait_units"))
        and row["material_wait_orders"] <= row["open_orders"]
        and row["material_wait_orders"] <= row["material_wait_units"] <= 6 * row["material_wait_orders"]
        and (row["material_wait_orders"] or not row["oldest_material_wait_hours"])
        and row["busy_machines"] <= row["busy_workers"] <= row["in_service_units"]
        and row["busy_workers"] + row["available_workers"] <= WORKERS
        and row["busy_machines"] + row["available_machines"] <= MACHINES
        and row["machine_occupancy"] == round(row["busy_machines"] / MACHINES, 9)
    ):
        raise ValueError("Inconsistent workload, state or completion.")


def make_group(task):
    from app.schemas import Item

    orders = generate(seed=task["order_seed"], load=task["load"], count=SAMPLE_SIZE,
                      warmup_days=WARMUP, capacity_per_day=task["capacity"])
    actuals = simulate(orders, seed=task["factory_seed"], disturbance=task["disturbance"])
    active, rows = [], []
    for order in orders:
        if not order["warmup"]:
            item = Item.model_validate(order["item"]).model_dump()
            now = order["arrival"]
            active, queue, features = snapshot(active, actuals, now)
            dims, params = item["dimensions_mm"], item["product_parameters"]
            arms, slatted = int(params["armrests"]), int(params["back_style"] == "slatted")
            features.update(
                width_mm=dims["width"], height_mm=dims["height"], depth_mm=dims["depth"],
                quantity=item["quantity"], armrests=arms, slatted=slatted,
                painted=int(item["finish"] == "painted"), hold_hours=int(item["coating_min_drying_hours"]),
                component_count=item["quantity"] * (8 + 2 * arms + 4 * slatted),
                simpy_lead_days=forecast(item, queue, now),
            )
            # Join the current order's label only after the inputs are fixed.
            actual = actuals[order["id"]]
            packed = actual["finish"]
            if (packed <= now or len(actual["units"]) != item["quantity"]
                    or any(trace[-1]["stage"] != "packing" for trace in actual["units"])
                    or packed != max(trace[-1]["finish"] for trace in actual["units"])):
                raise ValueError("Invalid final packing label.")
            row = {**features, TARGET: lead(now, packed)}
            validate(row)
            audit = dict(scenario=task["scenario"], stream_id=task["group"],
                         order_id=order["id"], accepted_at=now.isoformat(), packed_at=packed.isoformat(),
                         completion_date=packed.date().isoformat(),
                         elapsed_hours=round((packed - now).total_seconds() / 3600, 9))
            rows.append((row, audit))
        active.append(order)
    if len(rows) != SAMPLE_SIZE:
        raise ValueError("Wrong number of evaluated orders in a stream.")
    return rows


def _write(path, rows, columns):
    with path.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(output, *, workers):
    if workers < 1:
        raise ValueError("Use a positive process count.")
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise FileExistsError("Select an empty directory to preserve previous results.")
    output.mkdir(parents=True, exist_ok=True)
    config = json.loads(DESIGN.read_text(encoding="utf8"))
    tasks = plan(config)
    sets = {name: [] for name in SPLITS}
    audit_rows, ids = [], set()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i, (task, rows) in enumerate(zip(tasks, pool.map(make_group, tasks), strict=True), 1):
            split = task["split"]
            for row, audit in rows:
                if audit["order_id"] in ids or audit["stream_id"] != task["group"]:
                    raise ValueError("Duplicate order or overlapping stream.")
                ids.add(audit["order_id"])
                sets[split].append(row)
                audit_rows.append(dict(split=split, row_number=len(sets[split]), **audit))
            if i % 10 == 0:
                print(f"Prepared {i}/{len(tasks)} independent streams", flush=True)
    sizes = {split: len(data) for split, data in sets.items()}
    if sizes != {"train": 10500, "validation": 2250, "test": 2250}:
        raise ValueError("Incomplete ML partitions.")
    hashes = {f"{name}.csv": _write(output / f"{name}.csv", rows, (*FEATURES, TARGET))
              for name, rows in sets.items()}
    hashes["audit.csv"] = _write(output / "audit.csv", audit_rows, list(audit_rows[0]))
    profile, _, model_hash = calibration()
    manifest = dict(
        synthetic=True, scope="solid wood chairs only", model_fitted_in_this_run=False,
        target=TARGET, features=FEATURES, optional_benchmark_feature="simpy_lead_days",
        source_label="independent factory emulator, final packing across all units",
        sizes=sizes, total_rows=len(ids), groups_per_scenario=SPLITS, rows_per_stream=SAMPLE_SIZE,
        warmup_workdays=WARMUP, disjoint_streams=True, disjoint_from_hypothesis_and_history_seeds=True,
        seed=config["seed"], namespace=NAMESPACE, profile_digest=profile["profile_digest"],
        stage_model_sha256=model_hash, workers_per_shift=WORKERS, physical_machines=MACHINES,
        emulator_parameters_sha256=hashlib.sha256((ROOT / "emulator/parameters.json").read_bytes()).hexdigest(),
        sha256=hashes, streams=tasks,
    )
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    return sizes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    print(json.dumps(run(args.output, workers=args.workers)))


if __name__ == "__main__":
    main()
