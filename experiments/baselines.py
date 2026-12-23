"""Historical and static capacity policies for the paired chair experiment."""
from datetime import datetime, timedelta
from fractions import Fraction
from math import ceil, floor, isfinite

from .generator import EPOCH, SHIFT_HOURS, ZONE, work_instant


def b1(history: list[int], buffer: float = 0.2) -> int:
    """Use only completed lead times from the independent history sample."""
    if not history or any(type(value) is not int or value < 1 for value in history):
        raise ValueError("B1 needs positive integer working days from completed orders.")
    if not isfinite(buffer) or buffer < 0:
        raise ValueError("The buffer must be a finite nonnegative fraction.")
    # Use the specified decimal fraction exactly. A near-integer float must
    # never round a mathematically exact whole-day promise up another day.
    mean = Fraction(sum(history), len(history))
    return ceil(mean * (1 + Fraction(str(buffer))))


def station_finish(previous: float, backlog: float, capacity: float, work: float) -> float:
    """B2 recurrence, in shifts. Backlog and work are nominal hours."""
    if not all(isfinite(x) and x >= 0 for x in (previous, backlog, work)):
        raise ValueError("Previous time, backlog and work must be finite and nonnegative.")
    if not isfinite(capacity) or capacity <= 0:
        raise ValueError("A positive finite daily capacity is required.")
    return max(previous, backlog / capacity) + work / capacity


def _clock(when: datetime) -> float:
    """Cumulative weekday shift hours with nights and weekends removed."""
    weeks, day = divmod((when.date() - EPOCH.date()).days, 7)
    if day >= 5:
        return (weeks + 1) * 5 * SHIFT_HOURS
    opening = when.replace(hour=9, minute=0, second=0, microsecond=0)
    today = (when - opening).total_seconds() / 3600
    return (weeks * 5 + day) * SHIFT_HOURS + min(SHIFT_HOURS, max(0, today))


class StaticBook:
    """Nominal hours due at each station, with no emulator state or outcomes."""

    def __init__(self, profile: dict, minutes: dict, *, calendar=None):
        # An omitted calendar preserves the original published experiment.
        self.calendar = calendar
        self.clock = _clock if calendar is None else calendar.clock
        self.instant = work_instant if calendar is None else calendar.instant
        self.minutes = dict(minutes)
        self.capacity = {}
        for stage, resources in profile["stations"].items():
            workers, devices = resources["workers"], resources["machines"]
            if devices is None and resources["kind"] == "manual_worker_pool":
                devices = workers
            if any(type(x) is not int or x < 1 for x in (workers, devices)):
                raise ValueError(f"Missing nominal capacity for {stage}.")
            shift = SHIFT_HOURS if calendar is None else calendar.productive_hours(stage)
            self.capacity[stage] = shift * min(workers, devices)
        if profile["drying_racks"] != 1 or profile["drying_workers"] != 1:
            raise ValueError("This B2 profile requires one staffed drying tunnel.")
        self.batch_size = profile["units_per_rack"]
        self.cycle = profile["drying_cycle_minutes"] / 60
        self.hold = profile["packing_min_hours"]
        if type(self.batch_size) is not int or self.batch_size <= 0:
            raise ValueError("Batch capacity must be a positive integer.")
        if not 0 < self.cycle <= SHIFT_HOURS or not isfinite(self.hold) or self.hold <= 0:
            raise ValueError("Check the tunnel cycle and minimum holding time.")
        self.capacity["drying"] = SHIFT_HOURS
        self.backlog = dict.fromkeys(self.capacity, 0.0)
        self.last = None

    def _dry(self, ready: float, batches: int, minimum: float) -> float:
        """Use whole staffed cycles, then let the hold continue outside shifts."""
        duration = timedelta(hours=self.cycle)
        for _ in range(batches):
            start = self.instant(ready)
            close = start.replace(hour=17, minute=0, second=0, microsecond=0)
            if start + duration > close:
                start = self.instant(self.clock(close))
            exit_time = start + duration
            ready = self.clock(exit_time)
        return self.clock(exit_time + timedelta(hours=max(minimum, self.hold)))

    def quote(self, arrival: datetime, item: dict) -> int:
        """Accept one order and return the inclusive number of working days."""
        from app.ml_duration import ROUTE, unit_hours

        if arrival.utcoffset() is None:
            raise ValueError("Supply a timezone-aware arrival.")
        arrival = arrival.astimezone(ZONE)
        if arrival.weekday() >= 5 or not 9 <= arrival.hour < 17:
            raise ValueError("Orders must arrive within the weekday shift.")
        if self.last is not None and arrival < self.last:
            raise ValueError("Accept orders in chronological order.")
        if (item["product_type"] != "chair" or item["material"] != "solid_wood"
                or item["finish"] not in ("raw", "painted")):
            raise ValueError("This experiment covers the wooden-chair profile only.")
        quantity = item["quantity"]
        if type(quantity) is not int or quantity < 1:
            raise ValueError("A positive integer quantity is required.")
        hours = unit_hours(item, self.minutes, study_chair=self.calendar is None)
        now = self.clock(arrival)
        elapsed = 0 if self.last is None else (now - self.clock(self.last)) / SHIFT_HOURS
        # Deplete the whole book once, including stations bypassed by this order.
        book = {s: max(0.0, self.backlog[s] - elapsed * c) for s, c in self.capacity.items()}
        finish = 0.0
        for stage in ROUTE:
            if not hours[stage]:
                continue
            capacity = self.capacity[stage]
            if stage == "drying":
                batches = ceil(quantity / self.batch_size)
                work = batches * self.cycle
                start = now + SHIFT_HOURS * max(finish, book[stage] / capacity)
                end = self._dry(start, batches, item["coating_min_drying_hours"])
                finish = (end - now) / SHIFT_HOURS
            else:
                work = quantity * hours[stage]
                finish = station_finish(finish, book[stage], capacity, work)
            book[stage] += work
        self.backlog, self.last = book, arrival
        # A finish exactly at closing belongs to the shift just worked.
        first_day = floor(now / SHIFT_HOURS)
        return max(1, ceil(now / SHIFT_HOURS + finish - 1e-12) - first_day)
