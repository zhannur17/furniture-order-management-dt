"""Seeded prototype estimates based on the showroom's synthetic factory model."""

import math
import random
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from statistics import mean
from time import perf_counter

from .schemas import (
    Estimate,
    FactoryStatus,
    OrderInput,
    Reason,
    Simulation,
    StationStatus,
)

HOURS_PER_DAY = 8
HORIZON_DAYS = 10
RUNS = 200
SEED = 42

# One machine per station. Each entry gives the daily breakdown probability
# and mean repair hours from the browser prototype.
STATIONS = {
    "panel_cutting": (0.03, 3),
    "edge_banding": (0.04, 2),
    "drilling": (0.03, 2),
    "cnc": (0.08, 6),
    "painting": (0.06, 4),
    "staging": (0.01, 1),
}
CNC_HOURS = {
    "solid_wood": (0.6, 0.2),
    "mdf": (0.4, 0.13),
    "laminated_chipboard": (0.1, 0.03),
}
FINISH_HOURS = {
    "painted": (0.5, 0.35),
    "veneer": (0.3, 0.18),
    "raw": (0.2, 0.08),
    "laminated": (0, 0),
}


@dataclass(frozen=True)
class Stock:
    quantity: int
    unit: str
    area_m2: float
    lead_days: int


STOCK = {
    "laminated_chipboard": Stock(46, "sheets", 5.8, 5),
    "mdf": Stock(4, "sheets", 5.8, 6),
    "solid_wood": Stock(30, "panels", 1.5, 8),
}

# B1 uses an illustrative historical fixture until actual lead times are available.
HISTORICAL_LEAD_DAYS = (9, 15, 11, 12, 14, 10, 13)
B1_BUFFER_DAYS = 2
B2_PLANNED_UTILIZATION = 0.70


class MaterialShortage(Exception):
    def __init__(self, details: list[dict]):
        super().__init__("Not enough of the selected material is in stock.")
        self.details = details


def _work_date(start: date, index: int) -> date:
    """Convert a working-day index to a date, with day zero the first weekday."""
    if start.weekday() >= 5:
        start += timedelta(days=7 - start.weekday())
    weeks, remainder = divmod(index, 5)
    days = weeks * 7 + remainder
    if start.weekday() + remainder >= 5:
        days += 2
    return start + timedelta(days=days)


def _panel_area(item: dict) -> float:
    dims = item["dimensions_mm"]
    w, h, d = dims["width"], dims["height"], dims["depth"]
    return (2 * h * d + 2 * w * d + w * h) * 1.3 / 1_000_000


def _materials(items: list[dict]) -> dict[str, int]:
    amounts = Counter()
    for item in items:
        material = item["material"]
        area = _panel_area(item) * item["quantity"] * 1.15  # 15% cutting allowance
        amounts[material] += area / STOCK[material].area_m2
    return {material: math.ceil(units) for material, units in amounts.items()}


def check_materials(
    items: list[dict],
    active_items: list[list[dict]],
    as_of: datetime,
    allow_backorder: bool,
) -> list[dict]:
    """Check against demo stock less open orders' reservations; return backorders."""
    reserved = Counter()
    for active in active_items:
        reserved.update(_materials(active))

    shortages = []
    for material, needed in _materials(items).items():
        stock = STOCK[material]
        available = max(0, stock.quantity - reserved[material])
        if needed > available:
            shortages.append(
                {
                    "material": material,
                    "needed": needed,
                    "unit": stock.unit,
                    "in_stock": available,
                    "next_delivery_date": _work_date(
                        as_of.date(), stock.lead_days
                    ).isoformat(),
                }
            )
    if shortages and not allow_backorder:
        raise MaterialShortage(shortages)
    return shortages


def _station_hours(items: list[dict]) -> dict[str, float]:
    hours = dict.fromkeys(STATIONS, 0.0)
    for item in items:
        quantity = item["quantity"]
        area = _panel_area(item)
        options = item.get("options", [])
        cnc_setup, cnc_rate = CNC_HOURS[item["material"]]
        finish_setup, finish_rate = FINISH_HOURS[item["finish"]]
        hours["panel_cutting"] += (0.4 + 0.22 * area) * quantity
        hours["edge_banding"] += (0.3 + 0.20 * area) * quantity
        hours["drilling"] += (0.2 + 0.10 * area + (0.2 if options else 0)) * quantity
        hours["cnc"] += (cnc_setup + cnc_rate * area) * quantity
        hours["painting"] += (finish_setup + finish_rate * area) * quantity
        staging = (
            0.3
            + 0.05 * area
            + 0.3 * ("led_light" in options)
            + 0.2 * ("mirror_door" in options)
        )
        hours["staging"] += staging * quantity
    return hours


def factory_status(active_items: list[list[dict]], as_of: datetime) -> FactoryStatus:
    """Estimate booked station hours over the next ten weekdays from open orders."""
    load = Counter()
    queue = Counter()
    for items in active_items:
        hours = _station_hours(items)
        load.update(hours)
        queue.update(station for station, work in hours.items() if work > 0)
    capacity = HORIZON_DAYS * HOURS_PER_DAY
    stations = [
        StationStatus(
            station=station,
            utilization=round(min(1, load[station] / capacity), 4),
            queue_length=queue[station],
            work_ahead_hours=round(load[station], 2),
            free_capacity_hours=round(max(0, capacity - load[station]), 2),
        )
        for station in STATIONS
    ]
    return FactoryStatus(
        as_of=as_of,
        stations=stations,
        orders_in_progress=len(active_items),
        bottleneck=max(STATIONS, key=load.__getitem__) if active_items else None,
    )


def _finish_date(start: date, hours: float) -> date:
    return _work_date(start, max(0, math.ceil(hours / HOURS_PER_DAY) - 1))


def build_estimate(
    order: OrderInput,
    active_items: list[list[dict]],
    as_of: datetime,
    compare: bool = False,
) -> tuple[Estimate, dict | None]:
    started = perf_counter()
    items = [item.model_dump() for item in order.items]
    shortages = check_materials(items, active_items, as_of, order.allow_backorder)
    material_wait = max((STOCK[s["material"]].lead_days for s in shortages), default=0)
    status = factory_status(active_items, as_of)
    route_hours = _station_hours(items)
    drying = any(item["finish"] in ("painted", "veneer") for item in items)

    rng = random.Random(SEED)
    queue_wait = Counter()
    finish_dates = []
    for _ in range(RUNS):
        elapsed = material_wait * HOURS_PER_DAY
        for station in status.stations:
            name = station.station
            if not route_hours[name]:
                continue
            # Mean-one log-normal multipliers for booked and incoming work.
            ready = station.work_ahead_hours * rng.lognormvariate(-(0.18**2) / 2, 0.18)
            wait = max(0, ready - elapsed)
            process = route_hours[name] * rng.lognormvariate(-(0.20**2) / 2, 0.20)
            queue_wait[name] += wait
            elapsed += wait + process
            daily_risk, repair = STATIONS[name]
            if rng.random() < 1 - (1 - daily_risk) ** (
                (wait + process) / HOURS_PER_DAY
            ):
                elapsed += rng.expovariate(1 / repair)
            if name == "painting" and drying:
                elapsed += HOURS_PER_DAY * rng.uniform(0.8, 1.2)
        finish_dates.append(_finish_date(as_of.date(), elapsed))

    finish_dates.sort()
    probability = sum(result <= order.requested_date for result in finish_dates) / RUNS
    reasons = []
    if shortages:
        materials = ", ".join(short["material"] for short in shortages)
        reasons.append(
            Reason(
                station="materials",
                effect_days=material_wait,
                note=f"Waiting for replenishment of {materials}.",
            )
        )
    queued = max(status.stations, key=lambda station: queue_wait[station.station])
    if queue_wait[queued.station] > 0:
        reasons.append(
            Reason(
                station=queued.station,
                effect_days=round(
                    queue_wait[queued.station] / (RUNS * HOURS_PER_DAY), 2
                ),
                note=f"{queued.queue_length} booked orders require this station.",
            )
        )
    longest = max(route_hours, key=route_hours.get)
    reasons.append(
        Reason(
            station=longest,
            effect_days=round(route_hours[longest] / HOURS_PER_DAY, 2),
            note=f"Longest planned operation at {route_hours[longest]:.1f} hours.",
        )
    )

    estimate = Estimate(
        earliest=finish_dates[round(0.05 * (RUNS - 1))],
        most_likely=finish_dates[round(0.50 * (RUNS - 1))],
        latest=finish_dates[round(0.95 * (RUNS - 1))],
        probability_on_requested_date=probability,
        assessment="on_time"
        if probability >= 0.8
        else "at_risk"
        if probability >= 0.5
        else "late",
        material_ready_date=max(
            (s["next_delivery_date"] for s in shortages), default=None
        ),
        reasons=reasons,
        simulation=Simulation(
            runs=RUNS,
            seed=SEED,
            factory_state_time=as_of,
            duration_seconds=round(perf_counter() - started, 5),
        ),
    )
    comparison = None
    if compare:
        planned_hours = B2_PLANNED_UTILIZATION * HORIZON_DAYS * HOURS_PER_DAY
        elapsed = material_wait * HOURS_PER_DAY
        for station, hours in route_hours.items():
            if hours:
                elapsed = max(elapsed, planned_hours) + hours
                if station == "painting" and drying:
                    elapsed += HOURS_PER_DAY
        b1_days = round(mean(HISTORICAL_LEAD_DAYS)) + B1_BUFFER_DAYS
        comparison = {
            "digital_twin": estimate.most_likely.isoformat(),
            "b1_average_lead_time_plus_buffer": _work_date(
                as_of.date(), b1_days
            ).isoformat(),
            "b2_static_capacity_check": _finish_date(as_of.date(), elapsed).isoformat(),
        }
    return estimate, comparison
