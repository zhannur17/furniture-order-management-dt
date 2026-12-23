"""A single completion forecast from learned operation times and a finite-resource twin."""

import math
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from statistics import mean
from time import perf_counter

from .factory_twin import simulate, ZONE
from .reference_profile import is_reference_profile, profile_scope_issues
from .technology import construction
from .factory_resources import load_resources, normalize_resources, capacities as resource_capacities, is_documented, missing_fields
from .ml_duration import cycle_durations, equipment_durations, learned_durations, unit_hours, ROUTE, COATING_MINIMUM_HOURS, ModelUnavailable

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

STATIONS = {station: None for station in ROUTE}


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
    return construction(item)['area_m2']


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


def _station_hours(items: list[dict], config=None, minutes=None) -> dict[str, float]:
    if minutes is None:
        minutes, _ = cycle_durations() if is_reference_profile(config) else learned_durations()
    hours = dict.fromkeys(ROUTE,0.0)
    for item in items:
        for stage,value in _unit_hours(item,minutes,config).items():
            hours[stage] += (0 if stage in item.get('_completed_stages',[]) else value)*item['quantity']
    return hours


def _unit_hours(item, minutes, config=None, *, study=False):
    eligible = is_reference_profile(config) and not profile_scope_issues([item])
    # The complete stage is the unit of work. An assigned device adjusts
    # relative speed at dispatch, never the absolute duration of a stage.
    hours = unit_hours(item, minutes, study_chair=study)
    if eligible and item["finish"] == "painted":
        hours["drying"] = config["drying_cycle_minutes"] / 60
    return hours


def _reference_load(active_items, as_of, config):
    """Nominal booked station-hours in the next ten staffed dates, including today if open."""
    from .factory_twin import CLOSE, DAY, HOUR, ShiftClock
    from .reference_twin import simulate_reference
    clock = ShiftClock(as_of, production_calendar=True)
    machines, workers = resource_capacities(config)
    budget = Counter()
    horizon = clock.start
    for _ in range(HORIZON_DAYS):
        opening, _ = clock.window(horizon, "packing")
        horizon = (opening // DAY) * DAY + CLOSE
    for stage in ROUTE:
        cursor = clock.start
        while cursor < horizon:
            begin, end = clock.window(cursor, stage)
            budget[stage] += (end-begin) / HOUR * min(workers[stage], machines[stage])
            cursor = end
    work, occupied = Counter(), Counter()
    queued = {stage: set() for stage in ROUTE}
    jobs = _jobs([], active_items, as_of, cycle_durations()[0], 0, config)
    results, _ = simulate_reference(jobs, as_of, config, production_calendar=True)
    for (order, _, _), result in results.items():
        for op in result["timeline"]:
            if op["passive"]:
                continue
            stage = op["station"]
            queued[stage].add(order)
            if not op.get("records_batch_work", True):
                continue
            work[stage] += op["hours"]
            for seg in op["work_segments"]:
                begin, end = (clock.tick(datetime.fromisoformat(seg[key])) for key in ("start", "finish"))
                occupied[stage] += max(0, min(horizon, end)-begin) / HOUR
    rows = []
    for stage in ROUTE:
        rows.append(StationStatus(station=stage, queue_length=len(queued[stage]),
            work_ahead_hours=round(work[stage], 2), free_capacity_hours=round(max(0, budget[stage]-occupied[stage]), 2),
            utilization=round(min(1., occupied[stage]/budget[stage]), 4)))
    bottleneck = max(ROUTE, key=lambda s: work[s]/budget[s]) if sum(work.values()) else None
    return FactoryStatus(as_of=as_of, orders_in_progress=len(active_items), bottleneck=bottleneck,
                         configuration_status="reference_profile", profile_info=config, stations=rows)


def factory_status(active_items: list[list[dict]], as_of: datetime) -> FactoryStatus:
    """Estimate booked station hours over the next ten weekdays from open orders."""
    try:
        config = load_resources()
    except (ValueError, OSError) as exc:
        raise ModelUnavailable("Workshop resource settings are unavailable. Check the configuration before estimating.") from exc
    if is_reference_profile(config):
        return _reference_load(active_items, as_of, config)
    load = Counter()
    queue = Counter()
    for items in active_items:
        hours = _station_hours(items,config)
        load.update(hours)
        queue.update(station for station, work in hours.items() if work > 0)
    if not is_documented(config):
        return FactoryStatus(as_of=as_of,orders_in_progress=len(active_items),bottleneck=None,
            configuration_status='missing_verified_capacity',missing_data=missing_fields(config),
            stations=[StationStatus(station=stage,utilization=None,queue_length=queue[stage],work_ahead_hours=None,free_capacity_hours=None) for stage in ROUTE])
    machines,workers=resource_capacities(config)
    effective={stage:(machines[stage] if stage=="drying" else min(machines[stage],workers[stage])) for stage in ROUTE}
    capacity = HORIZON_DAYS * HOURS_PER_DAY
    stations = [
        StationStatus(
            station=station,
            utilization=round(min(1, load[station] / ((14*24 if station=="drying" else capacity)*effective[station])), 4),
            queue_length=queue[station],
            work_ahead_hours=round(load[station], 2),
            free_capacity_hours=round(max(0, (14*24 if station=="drying" else capacity)*effective[station] - load[station]), 2),
        )
        for station in STATIONS
    ]
    return FactoryStatus(
        as_of=as_of,
        configuration_status='reference_profile' if is_reference_profile(config) else 'documented_inputs',
        profile_info=config if is_reference_profile(config) else None,
        stations=stations,
        orders_in_progress=len(active_items),
        bottleneck=max(STATIONS, key=lambda stage:load[stage]/((14*24 if stage=='drying' else capacity)*effective[stage])) if active_items else None,
    )


def _finish_date(start: date, hours: float) -> date:
    return _work_date(start, max(0, math.ceil(hours / HOURS_PER_DAY) - 1))


def _material_day(items):
    """The whole order is released together once all reported materials are ready."""
    values = [date.fromisoformat(str(item["material_available_on"])) for item in items
              if item.get("material_available_on")]
    return max(values, default=None)


def _jobs(items, active_items, as_of, minutes, material_wait, config, *, study=False):
    machines, _ = resource_capacities(config)
    reference = is_reference_profile(config)
    jobs = []
    target = len(active_items)
    for order_index, booked in enumerate([*active_items, items]):
        ready = as_of
        active_cure = next((i["_active_stage_not_before"] for i in booked
                            if i.get("_active_stage") == "drying" and i.get("_active_stage_not_before")), None)
        if active_cure:
            deadline = datetime.fromisoformat(active_cure)
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=ZONE)
            remaining = max(0, (deadline - as_of).total_seconds() / 3600)
            if not reference:
                # A manual stage covers all units. Reserve a single envelope, once per rack.
                for rack in range(machines["drying"]):
                    jobs.append({"id": (order_index, -1, rack), "hours": {"drying": remaining}, "ready": as_of})
                ready = max(ready, deadline)
        if order_index == target and material_wait:
            ready = datetime.combine(_work_date(as_of.date(), material_wait), datetime.min.time(), ZONE).replace(hour=9)
        supplied = _material_day(booked)
        if supplied is not None:
            ready = max(ready, datetime.combine(supplied, datetime.min.time(), ZONE).replace(hour=9))
        for item_index, item in enumerate(booked):
            hours = _unit_hours(item, minutes, config, study=study)
            for stage in item.get("_completed_stages", []):
                hours[stage] = 0.0
            ambient = reference and bool(profile_scope_issues([item]))
            details = {"ready": ready, "hours": hours, "ambient": ambient,
                       "cure_hours": max(config.get("packing_min_hours", 0), item.get("coating_min_drying_hours") or 0)}
            if reference and not ambient and not study:
                details["equipment_factors"] = equipment_durations()[1]
            if active_cure:
                if reference and hours["drying"]:
                    details["cure_ready_at"] = deadline
                hours["drying"] = 0.0
            for unit in range(item["quantity"]):
                jobs.append(dict(details, id=(order_index, item_index, unit)))
    return jobs


def _route(results, target, reference):
    timeline, finishes = [], []
    for (order_index, item_index, unit), result in results.items():
        if order_index != target:
            continue
        finishes.append(result["finish"])
        for operation in result["timeline"]:
            source = "trained_random_forest_with_explicit_technology_rules"
            if operation.get("equipment_model_used"):
                source = "unit_cycle_random_forest_with_relative_device_speed"
            if operation["station"] == "drying":
                source = ("published_tunnel_and_packing_guidance"
                          if reference and operation.get("phase") != "ambient"
                          else "trained_random_forest_with_coating_floor")
            timeline.append({**operation, "item_index": item_index, "unit": unit + 1, "duration_source": source})
    timeline.sort(key=lambda op: (op["start"], op["item_index"], op["unit"]))
    return max(finishes), timeline, finishes


def _schedule(items, active_items, as_of, minutes, material_wait, config):
    """Reproduce the historical one-schedule experiment and its original workload factors."""
    reference = is_reference_profile(config)
    jobs = _jobs(items, active_items, as_of, minutes, material_wait, config, study=reference)
    if reference:
        from .reference_twin import simulate_reference
        results, summary = simulate_reference(jobs, as_of, config)
    else:
        machines, workers = resource_capacities(config)
        results = simulate(jobs, as_of, route=ROUTE, capacities=machines, worker_capacities=workers)
        summary = {}
    return (*_route(results, len(active_items), reference), summary)


def missing_capacity_estimate(requested_date,items,as_of,config=None):
    config=config or load_resources()
    minutes,info=learned_durations()
    info.update({'resource_configuration':config,'capacity_data_missing':True,
                 'calendar_forecast_computed':False,'station_capacities':{},'historical_total_leadtime_model_used':False})
    return Estimate(method='capacity_data_missing',assessment='insufficient_data',
        scheduled_completion=None,earliest=None,most_likely=None,latest=None,timeline=[],
        model_info=info,production_summary={'units':sum(i['quantity'] for i in items)},
        deadline_plan={'status':'insufficient_data','requested_date':requested_date.isoformat(),
                       'requested_date_feasible':None,'recommended_commitment':None,'operational_completion':None,
                       'current_configuration':config,'candidate':None,'missing_data':missing_fields(config),
                       'reason':"The available sources do not establish this workshop's capacity. No calendar date was calculated."},
        reasons=[Reason(station='capacity_data_missing',effect_days=0,note='Documented machine and worker counts and drying capacity are required. Counts such as 1/2/4/8/20 are not inserted automatically.')],
        simulation=Simulation(engine='SimPy',mode='not_run_missing_capacity',runs=0,seed=None,factory_state_time=as_of,duration_seconds=0))


def build_estimate(order: OrderInput, active_items: list[list[dict]], as_of: datetime,
                   compare: bool = False, *, resources: dict | None = None, plan_capacity: bool = True):
    """One P80 recommendation for a complete order, including every queued job."""
    from .forecast_runs import ForecastTrials

    started = perf_counter()
    as_of = as_of.astimezone(ZONE)
    items = [item.model_dump() for item in order.items]
    try:
        config = normalize_resources(resources) if resources is not None else load_resources()
    except (ValueError, OSError) as exc:
        raise ModelUnavailable("Workshop resource settings are unavailable. Check their source before estimating.") from exc
    if not is_documented(config):
        return missing_capacity_estimate(order.requested_date, items, as_of, config), None

    reference = is_reference_profile(config)
    catalog = reference and bool(profile_scope_issues(items))
    shortages = [] if reference else check_materials(items, active_items, as_of, order.allow_backorder)
    material_wait = max((STOCK[s["material"]].lead_days for s in shortages), default=0)
    reported_release = _material_day(items)
    ready_date = max([date.fromisoformat(s["next_delivery_date"]) for s in shortages]
                     + ([reported_release] if reported_release else []), default=None)
    late_release = None
    if material_wait:
        late_day = _work_date(as_of.date(), material_wait + 1)
        late_day = max(late_day, ready_date)
        late_release = datetime.combine(late_day, datetime.min.time(), ZONE).replace(hour=9)

    minutes, model = cycle_durations() if reference else learned_durations()
    jobs = _jobs(items, active_items, as_of, minutes, material_wait, config)
    trials = ForecastTrials(jobs, len(active_items), as_of, config, late_release, stage_cv=model.get("stage_cv"))
    results, summary, dates, stats = trials.forecast(order.requested_date)
    completion, timeline, finishes = _route(results, len(active_items), reference)
    finish = dates["p80"]
    feasible = finish <= order.requested_date
    route_hours = Counter()
    for event in timeline:
        route_hours[event["station"]] += event["hours"]
    assumptions = [
        "Random Forest supplies mean operation times. Product workload factors are engineering assumptions.",
        "Machine failures use the normal settings from verification plan section 6.1. Repair time occupies the assigned machine and worker.",
        "Work runs Monday to Friday, 09:00 to 17:00 Almaty. Passive coating holds continue through closed shifts.",
    ]
    if reference:
        from .factory_twin import reference_calendar_info
        model["forecast_version"] = "chair-cycle-v4"
        model["work_calendar"] = reference_calendar_info()
        assumptions += [
            "Stage-level variation is estimated from the 33 original baseline samples per stage.",
            "The five-day calendar includes Kazakhstan holidays within the listed coverage, a 50-minute break and daily setup allowances.",
            "Planning uses a composite workshop. Missing material dates mean stock is assumed ready.",
            "The schedule requires sufficient ambient storage through packing. Its actual capacity is unknown.",
            "Only qualifying solid-wood chairs use the reference tunnel. Other coated units dry in ambient space.",
        ]
    else:
        assumptions.append("The stock and supply lead times use the prototype inventory. A late delivery adds one workday.")
    deadline_plan = {
        "status": "catalog_planning" if catalog else "reference_profile" if reference else "documented_inputs",
        "requested_date": order.requested_date.isoformat(), "requested_date_feasible": feasible,
        "recommended_commitment": finish.isoformat(), "operational_completion": completion.isoformat(),
        "current_configuration": config, "candidate": None, "conditional_forecast": reference,
        "configuration_review_required": False, "capacity_search_enabled": False,
        "reason": "P80 is the 160th full-order packing time in 200 simulations, sorted from first to last.",
        "assumptions": assumptions,
    }
    capacities = dict(trials.machines)
    workers = dict(trials.workers)
    if any("equipment_factors" in job for job in jobs):
        indices = [i for i, item in enumerate(items) if not profile_scope_issues([item])]
        model["equipment_model"] = {**equipment_durations()[2], "item_indices": indices}
        assumptions.append("The full per-unit cycle is adjusted by relative device speed. No separate machine minutes or fixed waiting times are added.")
    if catalog:
        # The numeric tunnel capacity applies only to chairs. Ambient space has no measured limit.
        capacities["drying"] = None
        workers["drying"] = None
    model.update({
        "pipeline": "RF stage durations, product-specific work, 200 SimPy trials, P80 of final packing",
        "historical_total_leadtime_model_used": False, "technology_profiles": [construction(item) for item in items],
        "station_capacities": capacities, "worker_capacities": workers, "resource_configuration": config,
        "coating_minimum_hours": COATING_MINIMUM_HOURS,
        "reference_profile": reference, "catalog_planning": catalog, "conditional_forecast": reference,
        "calendar_forecast_computed": True, "backlog_orders": len(active_items),
        "backlog_units": sum(i["quantity"] for booked in active_items for i in booked),
        "planning_assumptions": assumptions, **summary,
    })
    reasons = []
    if reported_release:
        assumptions.append("Production waits for all materials. Reported availability is an input, not a verified inventory balance.")
        reasons.append(Reason(station="materials", effect_days=max(0,(reported_release-as_of.date()).days),
                              note=f"Latest reported material availability: {reported_release.isoformat()}."))
    if not stats["precision_target_met"]:
        deadline_plan["precision_review_required"] = True
        reasons.append(Reason(
            station="sampling_precision", effect_days=0,
            note="The 95% sampling interval for P80 exceeds 12 hours. Review the schedule before confirming."))
    if shortages:
        reasons.append(Reason(station="materials", effect_days=material_wait,
                              note="The order waits for the quoted material replenishment date."))
    drying = [row for row in timeline if row["station"] == "drying" and row["passive"]]
    if drying:
        longest_hold = max(row["hours"] for row in drying)
        text = f"Longest continuous coating hold before packing in the P80 schedule is {longest_hold:g} hours."
        if reference:
            if any(row.get("phase") == "tunnel" for row in timeline):
                text += " Eligible chairs first pass through the 25-minute batch tunnel."
            if any(row.get("phase") == "ambient" for row in drying):
                text += " Ambient drying begins after coating and requires free holding space."
        else:
            text += f" The configured racks accommodate {capacities['drying']} items at a time."
        reasons.append(Reason(station="drying", effect_days=longest_hold / 24, note=text))
    delayed = max(timeline, key=lambda op: op["waiting_hours"])
    if delayed["waiting_hours"]:
        reasons.append(Reason(station=delayed["station"], effect_days=round(delayed["waiting_hours"] / 24, 3),
                              note="Longest wait for an open shift or an available resource in the P80 schedule."))
    longest = max((stage for stage in route_hours if stage != "drying"), key=route_hours.get)
    reasons.append(Reason(station=longest, effect_days=round(route_hours[longest] / 8, 3),
                          note=f"Total time occupying this station in the selected schedule is {route_hours[longest]:.1f} hours."))
    estimate = Estimate(
        method="ml_simpy_hybrid", scheduled_completion=completion, timeline=timeline,
        deadline_plan=deadline_plan, model_info=model, **dates,
        production_summary={
            "units": len(finishes), "active_orders_ahead": len(active_items),
            "first_unit_completion": min(finishes).isoformat(), "last_unit_completion": completion.isoformat(),
            "calendar_days": round((completion - as_of).total_seconds() / 86400, 2), **summary,
            "basis": "All units from the P80 realization through the final packing operation.",
        },
        assessment="on_time" if feasible else "late",
        material_ready_date=ready_date,
        reasons=reasons, simulation=Simulation(
            engine="SimPy 4.1.1", mode="rf_monte_carlo_p80", factory_state_time=as_of,
            duration_seconds=round(perf_counter() - started, 5), **stats),
    )
    comparison = None
    if compare and not reference:
        # Static baseline uses nominal workload, independent of the selected sample.
        elapsed = material_wait * HOURS_PER_DAY
        for hours in _station_hours(items, config, minutes).values():
            if hours:
                elapsed = max(elapsed, B2_PLANNED_UTILIZATION * HORIZON_DAYS * HOURS_PER_DAY) + hours
        comparison = {
            "digital_twin": finish.isoformat(),
            "b1_average_lead_time_plus_buffer": _work_date(as_of.date(), round(mean(HISTORICAL_LEAD_DAYS)) + B1_BUFFER_DAYS).isoformat(),
            "b2_static_capacity_check": _finish_date(as_of.date(), elapsed).isoformat(),
        }
    return estimate, comparison
