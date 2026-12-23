"""External chair workshop used only for paired experiments. See UPC.md."""

from datetime import date, datetime, time, timedelta
from heapq import heappop, heappush
import json
import math
from pathlib import Path
from random import Random
from zoneinfo import ZoneInfo

PROFILE_PATH = Path(__file__).with_name("upc_chairs.json")
PROFILE = json.loads(PROFILE_PATH.read_text(encoding="utf8"))
ZONE = ZoneInfo("Asia/Almaty")
CLOSED = frozenset(date.fromisoformat(s) for s in PROFILE["weekday_closures"])
NET = PROFILE["shift_minutes"] - PROFILE["daily_setup_minutes"] - PROFILE["lunch_minutes"]
SERVICE = dict(PROFILE["nominal_minutes"],
               pack=NET / PROFILE["packing_proxy"]["simple_items_per_shift"])
NOMINAL_CHAIRS_PER_DAY = NET / (SERVICE["straight_cut"] + SERVICE["tenon"])
MACHINES = ("planer", "circular_saw", "band_saw", "shaper")
PASSIVE = PROFILE["passive_minutes"]
# Task, shared operator/workstation, visible order stage, incoming move minutes,
# passive time afterwards. UPC pp. 54–55, all 23 movements are included once.
PREP = (
    ("straighten", "planer", "cutting", 1.1, 0),
    ("straight_cut", "circular_saw", "cutting", 1.0 + 0.8 + 1.7, 0),
    ("mortise", "band_saw", "cutting", 1.3 + 0.7, 0),
    ("tenon", "circular_saw", "cutting", 0.2 + 2.2 + 0.4, 0),
    ("check_fit", "inspection", "cutting", 0.2 + 1.8, 0),
    ("curved_cut", "band_saw", "cutting", 3.7 + 0.2, 0),
    ("round_edges", "shaper", "cutting", 0.1 + 0.2, 0),
    ("assemble", "assembly", "assembly", 0.1 + 4.0 + 3.4, PASSIVE["glue"]),
)
COAT = (
    ("pre_sand", "finish", "puttying", 0.4 + 1.5, 0),
    ("fill", "finish", "puttying", 0.9, PASSIVE["filler"]),
    ("sand", "finish", "sanding", 0, 0),
    ("coat_one", "finish", "painting", 0.9, PASSIVE["coat_one"]),
    ("coat_two", "finish", "painting", 0, PASSIVE["coat_two"]),
)
PACK = (("pack", "finish", "packing", 0.2, 0),)
ROUTES = {True: PREP + COAT + PACK, False: PREP + PACK}


def _open(at):
    day = at.date()
    if at.hour >= 17:
        day += timedelta(days=1)
    while day.weekday() > 4 or day in CLOSED:
        day += timedelta(days=1)
    opened = datetime.combine(day, time(9), ZONE) + timedelta(minutes=PROFILE["daily_setup_minutes"])
    start = max(opened, at)
    if start.hour == 13:
        return datetime.combine(day, time(13), ZONE) + timedelta(minutes=PROFILE["lunch_minutes"])
    return start


def _advance(start, minutes, days=None):
    remaining = timedelta(minutes=minutes)
    while remaining:
        start = _open(start)
        if days is not None:
            days.add(start.date())
        close = datetime.combine(start.date(), time(13 if start.hour < 13 else 17), ZONE)
        if start + remaining <= close:
            return start + remaining
        remaining -= close - start
        start = close
    return start


def multiplier(random, cv):
    if not cv:
        return 1.0
    variance = math.log1p(cv * cv)
    return random.lognormvariate(-variance / 2, math.sqrt(variance))


def _validate(orders):
    seen = set()
    previous = None
    for order in orders:
        oid, at, item = order["id"], order["arrival"], order["item"]
        if oid in seen or not at.tzinfo or at.utcoffset() is None or (previous and at < previous):
            raise ValueError("Supply unique order IDs with chronological, timezone-aware arrivals")
        seen.add(oid)
        previous = at
        if (item["product_type"] != "chair" or item["material"] != "solid_wood"
                or item["finish"] not in ("painted", "raw")):
            raise ValueError("The UPC comparison covers raw and coated solid wood chairs only")
        if type(item["quantity"]) is not int or item["quantity"] < 1:
            raise ValueError("Quantity must be a positive integer")
        painted = item["finish"] == "painted"
        hold = item.get("coating_min_drying_hours") if painted else 0
        if painted and (type(hold) not in (float, int) or not math.isfinite(hold) or hold <= 0):
            raise ValueError("Coated chairs require the order's explicit hold in hours")
        yield oid, at.astimezone(ZONE), item["quantity"], painted, hold


def simulate(orders, *, seed: int, disturbance: str) -> dict[str, dict]:
    """Dispatch individual operations in readiness order with seven finite lanes.

    The heap contains one future request per chair. Shared equipment can be
    revisited. A waiting chair never occupies a machine during passive drying.
    """
    if type(seed) is not int or disturbance not in PROFILE["stress"]:
        raise ValueError("Supply an integer seed and one of none, normal or high")
    stress = PROFILE["stress"][disturbance]
    factory = {}
    streams = {}

    def rng(name):
        if name not in streams:
            streams[name] = Random(f"upc-v1:{seed}:{name}")
        return streams[name]

    def uptime(machine):
        mtbf = stress["mtbf_h"]
        return rng("failure:" + machine).expovariate(1 / (60 * mtbf)) if mtbf else math.inf

    def request(at, uid, task, unit):
        move = unit["route"][task][3]
        heappush(pending, (_advance(at, move), uid, task, unit))

    clocks = {m: uptime(m) for m in MACHINES}
    pending, free, days = [], {}, set()
    uid = 0
    defect = PROFILE["defect_proxy"]
    for oid, arrival, quantity, painted, hold in _validate(orders):
        shortage = rng("shortage").random() < stress["late_probability"]
        # UPC p. 48 reports 786 minutes of delay for 8 late receipts.
        ready = _advance(arrival, 786 / 8) if shortage else arrival
        counts = {"material_delays": int(shortage), "reworks": 0, "breakdowns": 0,
                  "setups": 0, "tunnel_batches": 0, "air_dry_holds": 0}
        traces = [[] for _ in range(quantity)]
        factory[oid] = {"counts": counts, "units": traces, "material_ready": ready}
        for trace in traces:
            uid += 1
            index = rng("defect").randrange(defect["chair_count"]) if disturbance != "none" else -1
            redo = None
            for task, key in (("assemble", "assembly"), ("sand", "sand"), ("coat_two", "coat_two")):
                if 0 <= index < defect[key]:
                    redo = task
                    break
                index -= defect[key]
            unit = dict(trace=trace, hold=hold, route=ROUTES[painted], counts=counts, redo=redo)
            request(ready, uid, 0, unit)

    while pending:
        ready, uid, task, unit = heappop(pending)
        name, lane, stage, move, wait = unit["route"][task]
        counts, trace = unit["counts"], unit["trace"]
        start = _open(max(ready, free.get(lane, ready)))
        redo = unit["redo"] == name
        counts["reworks"] += int(redo)
        minutes = SERVICE[name] * multiplier(rng("service:" + name), stress["cv"])
        if redo:
            minutes += SERVICE[name] * multiplier(rng("repeat:" + name), stress["cv"])
        repair = 0.0
        if lane in clocks:
            clocks[lane] -= minutes
            while clocks[lane] <= 0:
                counts["breakdowns"] += 1
                repair += rng("repair:" + lane).expovariate(1 / (60 * stress["mttr_h"]))
                clocks[lane] += uptime(lane)
        prior = len(days)
        end = _advance(start, minutes + repair, days)
        counts["setups"] += len(days) - prior
        free[lane] = end
        resume = end + timedelta(minutes=wait)
        detail = dict(operation=name, worker=lane, machine=lane if lane in clocks else None,
                      start=start, finish=end, incoming_move_minutes=move, service_minutes=minutes,
                      repair_minutes=repair, reworked=redo, passive_after_minutes=wait)
        if not trace or trace[-1]["stage"] != stage:
            trace.append(dict(stage=stage, start=start, operations=[]))
        trace[-1]["operations"].append(detail)
        trace[-1]["finish"] = resume
        if name == "coat_two":
            counts["air_dry_holds"] += 1
            release = resume + timedelta(hours=unit["hold"])
            trace.append(dict(stage="drying", start=resume, air_dry_start=resume,
                              finish=release, machine=None, worker=None))
            resume = release
        if task + 1 < len(unit["route"]):
            request(resume, uid, task + 1, unit)

    for outcome in factory.values():
        outcome["finish"] = max(trace[-1]["finish"] for trace in outcome["units"])
    return factory
