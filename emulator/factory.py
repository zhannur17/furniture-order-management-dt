"""A forward-only, finite-resource chair factory for evaluation.

Every route is acyclic, so scheduling one stage at a time in readiness order
implements a FIFO queue without calling the estimator, SimPy or a fitted model.
The source extracts and unverified modelling choices are in README.md.
"""

import json
import math
from datetime import datetime, time, timedelta
from heapq import heappop, heappush
from pathlib import Path
from random import Random
from statistics import fmean
from zoneinfo import ZoneInfo


ZONE = ZoneInfo("Asia/Almaty")
PARAMETERS = json.loads(Path(__file__).with_name("parameters.json").read_text(encoding="utf8"))
DAY = timedelta(days=1)
CALIBRATION_SIZE = 19


def _open(at, setup=0):
    """Earliest service instant after the daily, station-wide changeover."""
    day = at.date()
    if at.hour >= 17:
        day += DAY
    if day.weekday() >= 5:
        day += (7 - day.weekday()) * DAY
    return max(at, datetime.combine(day, time(9), ZONE) + timedelta(minutes=setup))


def _finish(start, minutes, setup, setup_days):
    """Suspend at 17:00 and continue after the next working day's changeover."""
    remaining = timedelta(minutes=minutes)
    while True:
        if setup:
            setup_days.add(start.date())
        close = datetime.combine(start.date(), time(17), ZONE)
        if start + remaining <= close:
            return start + remaining
        remaining -= close - start
        start = _open(close, setup)


def _delivery(at, workdays):
    for _ in range(workdays):
        at += DAY
        if at.weekday() >= 5:
            at += (7 - at.weekday()) * DAY
    return at


def _workload(item):
    """Independent implementation of the shared, uncalibrated chair specification."""
    dim = item["dimensions_mm"]
    w, d, h = (dim[key] / 1000 for key in ("width", "depth", "height"))
    params = item.get("product_parameters", {})
    components = 8 + 2 * bool(params.get("armrests")) + 4 * (params.get("back_style", "slatted") == "slatted")
    surface = max(0.25, (w * d + 0.4 * w * h + 0.24 * h) / 8.3)
    return {"cutting": surface, "assembly": components / 12, "puttying": surface,
            "sanding": surface, "painting": surface, "packing": math.sqrt(surface)}


def _multipliers(devices):
    # Use the first half of each machine's separate service measurements.
    means = [fmean(d["minutes"][:CALIBRATION_SIZE]) for d in devices]
    return {d["id"]: m / fmean(means) for d, m in zip(devices, means)}


def _variation(rng, cv):
    if not cv:
        return 1.0
    variance = math.log1p(cv * cv)
    return rng.lognormvariate(-variance / 2, math.sqrt(variance))


def _station(name, units, seed, disturbance):
    if not units:
        return
    spec = PARAMETERS["stations"][name]
    stress = PARAMETERS["stress"][disturbance]
    # Separate streams for each process. A later arrival cannot change an earlier
    # service draw by consuming draws in another stage of the factory.
    service = Random(f"{seed}:{name}:service")
    quality = Random(f"{seed}:{name}:quality")
    failures = Random(f"{seed}:{name}:failures")
    repairs = Random(f"{seed}:{name}:repairs")
    setup = spec["setup_minutes_daily"] if disturbance != "none" else 0
    setup_days = set()
    factors = _multipliers(spec["devices"])
    origin = min(unit["ready"] for unit in units)
    workers = [(origin, i) for i in range(spec["workers"])]
    devices = [(origin, device) for device in sorted(factors)]
    interval = stress["failure_interval_hours"]
    failure_rate = 1 / (60 * interval) if interval else 0
    uptime = {device: failures.expovariate(failure_rate) if interval else math.inf
              for device in factors}

    for unit in sorted(units, key=lambda u: u["ready"]):
        counts = unit["counts"]
        worker_free, worker = heappop(workers)
        machine_free, machine = heappop(devices) if devices else (origin, None)
        start = _open(max(unit["ready"], worker_free, machine_free), setup)
        nominal = spec["minutes"] * unit["workload"][name] * factors.get(machine, 1.0)
        minutes = nominal * _variation(service, stress["cv"])
        redo = disturbance != "none" and quality.random() > spec["yield"]
        if redo:
            counts["reworks"] += 1
            minutes += nominal * _variation(service, stress["cv"])

        # A device ages only during productive work. A breakdown keeps the
        # in-process unit on that lane until repair and the remaining work end.
        repair = 0.0
        if machine:
            uptime[machine] -= minutes
            while uptime[machine] <= 0:
                counts["breakdowns"] += 1
                repair += repairs.expovariate(1 / (60 * stress["repair_hours"]))
                uptime[machine] += failures.expovariate(failure_rate)

        previous = len(setup_days)
        end = _finish(start, minutes + repair, setup, setup_days)
        counts["setups"] += len(setup_days) - previous
        heappush(workers, (end, worker))
        if machine:
            heappush(devices, (end, machine))
        unit["ready"] = end
        unit["events"].append({
            "stage": name, "start": start, "finish": end,
            "worker": f"{name}-{worker + 1}", "machine": machine,
            "reworked": redo, "service_minutes": minutes, "repair_minutes": repair,
        })


def _tunnel(units):
    spec = PARAMETERS["dryer"]
    cycle = timedelta(minutes=spec["cycle_minutes"])
    queue = sorted(units, key=lambda u: u["ready"])
    index = batch = 0
    free = None
    while index < len(queue):
        ready = queue[index]["ready"]
        start = _open(max(ready, free) if free else ready)
        closing = datetime.combine(start.date(), time(17), ZONE)
        if start + cycle > closing:
            start = _open(closing)
        free = start + cycle
        batch += 1
        # Charge once, even if the batch includes units from several orders.
        queue[index]["counts"]["tunnel_batches"] += 1
        stop = min(index + spec["batch_limit"], len(queue))
        while index < stop and queue[index]["ready"] <= start:
            unit = queue[index]
            hold = max(spec["minimum_hold_hours"], unit["hold"])
            unit["ready"] = free + timedelta(hours=hold)
            unit["events"].append({
                "stage": "drying", "start": start, "tunnel_finish": free,
                "finish": unit["ready"], "batch": batch,
                "machine": "tunnel", "worker": "tunnel-1",
            })
            index += 1


def simulate(orders, *, seed: int, disturbance: str) -> dict[str, dict]:
    """Return experimental completion timestamps, traces and disruption counts.

    Input is ordered by acceptance time. A single trace is reused by all three
    methods for evaluation. Only past production events belong in a forecast.
    """
    if type(seed) is not int:
        raise ValueError("The emulator requires an integer seed")
    if disturbance not in PARAMETERS["stress"]:
        raise ValueError("Unknown disturbance setting")
    late_probability = PARAMETERS["stress"][disturbance]["late_probability"]
    deliveries = Random(f"{seed}:material")
    units, result = [], {}
    previous = None
    for order in orders:
        oid, item, at = order["id"], order["item"], order["arrival"]
        if oid in result:
            raise ValueError("Duplicate order ID")
        if at.tzinfo is None or at.utcoffset() is None:
            raise ValueError("Order arrival must include a time zone")
        at = at.astimezone(ZONE)
        if previous and at < previous:
            raise ValueError("Orders must be sorted by arrival")
        previous = at
        if (item["product_type"] != "chair" or item["material"] != "solid_wood"
                or item["finish"] not in ("painted", "raw")):
            raise ValueError("Emulator supports only solid wood chairs, raw or painted")
        if type(item["quantity"]) is not int or item["quantity"] <= 0:
            raise ValueError("Quantity must be a positive integer")
        coated = item["finish"] == "painted"
        hold = item.get("coating_min_drying_hours", 48) if coated else 0
        if coated and (not hold or not math.isfinite(hold) or hold < 0):
            raise ValueError("Painted chairs need a positive minimum hold")
        late = deliveries.random() < late_probability
        ready = _delivery(at, deliveries.choice(PARAMETERS["late_workdays"])) if late else at
        counts = {"material_delays": int(late), "reworks": 0, "breakdowns": 0,
                  "tunnel_batches": 0, "setups": 0}
        events = [[] for _ in range(item["quantity"])]
        result[oid] = {"counts": counts, "units": events, "material_ready": ready}
        workload = _workload(item)
        for trace in events:
            units.append({"ready": ready, "hold": hold, "workload": workload,
                          "counts": counts, "events": trace})

    painted = [unit for unit in units if unit["hold"]]
    for stage in ("cutting", "assembly"):
        _station(stage, units, seed, disturbance)
    for stage in ("puttying", "sanding", "painting"):
        _station(stage, painted, seed, disturbance)
    _tunnel(painted)
    _station("packing", units, seed, disturbance)
    for outcome in result.values():
        outcome["finish"] = max(trace[-1]["finish"] for trace in outcome["units"])
    return result
