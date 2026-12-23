"""SimPy scheduling for a supplied set of processing times and capacities."""
from datetime import datetime, time, timedelta
from heapq import heapreplace
from math import isfinite
from zoneinfo import ZoneInfo

import simpy

ZONE = ZoneInfo("Asia/Almaty")
ROUTE = ("panel_cutting", "edge_banding", "drilling", "cnc", "painting", "drying", "staging")
# Configuration assumptions, not measurements extracted from the research CSVs.
DRYING_HOURS = {"painted": 48.0, "veneer": 24.0, "raw": 0.0, "laminated": 0.0}


def next_shift(value):
    value = value.astimezone(ZONE)
    while value.weekday() >= 5 or value.hour >= 17:
        value = datetime.combine(value.date() + timedelta(days=1), time(9), ZONE)
    return datetime.combine(value.date(), time(9), ZONE) if value.hour < 9 else value


# Use integer microseconds in the SimPy clock. Repeated floating-point additions
# near a shift boundary could otherwise change resource or batch arrival order.
HOUR = 3_600_000_000
DAY = 24 * HOUR
OPEN = 9 * HOUR
CLOSE = 17 * HOUR
MINUTE = HOUR // 60
# Zenodo 18778397, Figure_Data row 24 and C11. Placement within the
# project's 8 h shift is a scheduling policy, not measured timestamps.
DAILY_SETUP = {"cutting": 50, "assembly": 5, "puttying": 0, "sanding": 5,
               "painting": 7, "drying": 0, "packing": 0}
BREAK_START = 13 * HOUR
BREAK_END = BREAK_START + 50 * MINUTE


def reference_calendar_info():
    from .work_calendar import calendar_info
    return {**calendar_info(), "setup_minutes": DAILY_SETUP.copy(),
            "break_start": "13:00", "break_end": "13:50",
            "basis": "Zenodo Figure_Data C11 and row 24. Setup at opening and break placement are planning assumptions."}


class ShiftClock:
    """Local wall-clock time with the preceding Monday at tick zero."""

    def __init__(self, origin, *, production_calendar=False):
        if origin.tzinfo is None:
            raise ValueError("Simulation timestamps must include a timezone.")
        local = origin.astimezone(ZONE)
        self.epoch = datetime.combine(local.date() - timedelta(days=local.weekday()), time(), ZONE)
        self.start = self.tick(local)
        self.production_calendar = production_calendar
        self.longest_window = CLOSE - OPEN
        if production_calendar:
            from .work_calendar import holiday_dates
            self.closed = {(d - self.epoch.date()).days for d in holiday_dates()}
            self.longest_window = max(BREAK_START - OPEN, CLOSE - BREAK_END)

    def window(self, tick, stage):
        """Next available interval. The historical experiment keeps its own clock."""
        if not self.production_calendar:
            start = shift_start(tick)
            return start, start // DAY * DAY + CLOSE
        day, offset = divmod(tick, DAY)
        if offset >= CLOSE:
            day += 1
            offset = 0
        while day % 7 >= 5 or day in self.closed:
            day += 1
            offset = 0
        base = day * DAY
        if offset < BREAK_START:
            return base + max(offset, OPEN + DAILY_SETUP[stage] * MINUTE), base + BREAK_START
        return base + max(offset, BREAK_END), base + CLOSE

    def tick(self, value):
        if value.tzinfo is None:
            raise ValueError("Simulation timestamps must include a timezone.")
        elapsed = value.astimezone(ZONE) - self.epoch
        return elapsed.days * DAY + elapsed.seconds * 1_000_000 + elapsed.microseconds

    def timestamp(self, tick):
        return self.epoch + timedelta(microseconds=tick)


def shift_start(tick):
    day, offset = divmod(tick, DAY)
    if offset >= CLOSE:
        day += 1
        offset = 0
    weekday = day % 7
    if weekday >= 5:
        return (day + 7 - weekday) * DAY + OPEN
    return day * DAY + max(OPEN, offset)


class Workstation:
    """Reserve each arrival's first available dedicated worker and device.

    Every request joins both queues in FIFO order. Once accepted, its duration
    and shift breaks are fixed. Recording the release times allows SimPy to
    advance directly to the completion event while other jobs run. A sequence
    number breaks simultaneous releases in the original assignment order.
    """

    def __init__(self, stage, workers, devices=None):
        self.stage = stage
        self.workers = [(0, i, f"{stage}-worker-position-{i+1}") for i in range(workers)]
        self.devices = [(0, i, device) for i, device in enumerate(devices or ())]
        self.sequence = max(workers, len(self.devices))

    def reserve(self, arrival, hours, repair, clock, timeline, equipment_factors=None):
        worker_ready, _, worker = self.workers[0]
        available = max(arrival, worker_ready)
        device = None
        if self.devices:
            device_ready, _, device = self.devices[0]
            available = max(available, device_ready)
        if not 0 <= repair <= hours:
            raise ValueError("Repair hours must be included in the total operation duration.")
        # A machine-specific forecast replaces the historical speed ratio.
        # Applying both would count the selected machine's speed twice.
        if equipment_factors is not None:
            factor = equipment_factors[device["id"]]
        else:
            factor = device["duration_factor"] if device else 1.0
        total = (hours - repair) * factor + repair
        start, closing = clock.window(available, self.stage)
        cursor = start
        remaining = round(total * HOUR)
        segments = [] if timeline is not None else None
        while True:
            end = min(cursor + remaining, closing)
            if segments is not None:
                segments.append({"start": clock.timestamp(cursor).isoformat(),
                                 "finish": clock.timestamp(end).isoformat(),
                                 "hours": round((end - cursor) / HOUR, 9), "worker_id": worker})
            remaining -= end - cursor
            if remaining <= 0:
                break
            cursor, closing = clock.window(end, self.stage)

        self.sequence += 1
        heapreplace(self.workers, (end, self.sequence, worker))
        if device:
            heapreplace(self.devices, (end, self.sequence, device))
        if timeline is not None:
            event = {
                "station": self.stage, "start": segments[0]["start"], "finish": segments[-1]["finish"],
                "hours": round(total, 9), "waiting_hours": round((start - arrival) / HOUR, 9),
                "passive": False, "work_segments": segments, "worker_id": worker,
                "device_id": device["id"] if device else None,
                "device_label": device["name"] if device else "Manual worker-only operation",
                "duration_factor": factor,
                "equipment_model_used": equipment_factors is not None,
                "duration_factor_basis": ("equipment RF relative to stage mean" if equipment_factors is not None
                                          else "source-derived branch normalization" if factor != 1.0 else "no machine-speed scaling"),
            }
            if repair:
                event["repair_hours"] = repair
            timeline.append(event)
        return start, end


def simulate(jobs, as_of, *, route=ROUTE, capacities=None, worker_capacities=None, trace=True):
    """Schedule one realization with explicit machine, worker and rack capacity.

    Each active job holds one machine and one dedicated worker together. Its
    service throughput is limited by the smaller pool. Each drying item holds
    a rack place continuously, including nights and weekends.
    """
    clock = ShiftClock(as_of)
    env = simpy.Environment(initial_time=clock.start)
    if not isinstance(capacities, dict) or any(type(capacities.get(s)) is not int or capacities[s] < 1 for s in route):
        raise ValueError("Explicit positive machine/drying capacity is required for every route station.")
    active = [s for s in route if s != "drying"]
    if not isinstance(worker_capacities, dict) or any(
        type(worker_capacities.get(s)) is not int or worker_capacities[s] < 1 for s in active
    ):
        raise ValueError("Explicit positive worker capacity is required for every active route station.")
    stations = {}
    for stage in active:
        count = min(capacities[stage], worker_capacities[stage])
        devices = [{"id": f"{stage}-machine-{i+1}", "name": "Configured machine", "duration_factor": 1.0}
                   for i in range(count)]
        stations[stage] = Workstation(stage, count, devices)
    rack_release = [0] * capacities.get("drying", 0)
    results = {}

    def order_process(job):
        timeline = [] if trace else None
        ready = job.get("ready", as_of)
        if ready > as_of:
            yield env.timeout(clock.tick(ready) - env.now)
        repairs = job.get("repair_hours", {})
        for stage in route:
            duration = job["hours"].get(stage, 0)
            if not isfinite(duration) or duration < 0:
                raise ValueError("Job hours must be finite and nonnegative.")
            if duration == 0:
                continue
            arrival = env.now
            if stage == "drying":
                start = max(arrival, rack_release[0])
                finish = start + round(duration * HOUR)
                heapreplace(rack_release, finish)
                if trace:
                    timeline.append({"station": stage, "start": clock.timestamp(start).isoformat(),
                                     "finish": clock.timestamp(finish).isoformat(), "hours": round(duration, 9),
                                     "waiting_hours": round((start - arrival) / HOUR, 9),
                                     "passive": True, "work_segments": []})
            else:
                _, finish = stations[stage].reserve(arrival, duration, repairs.get(stage, 0), clock, timeline)
            yield env.timeout(finish - arrival)
        results[job["id"]] = {"finish": clock.timestamp(env.now), "timeline": timeline or []}

    for job in jobs:
        env.process(order_process(job))
    env.run()
    return results
