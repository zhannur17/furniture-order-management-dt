"""Seeded synthetic research arrivals. No customer or training records are read."""
from datetime import datetime, timedelta
from math import isfinite
from random import Random
from zoneinfo import ZoneInfo


ZONE = ZoneInfo("Asia/Almaty")
EPOCH = datetime(2027, 1, 4, 9, tzinfo=ZONE)  # Monday at opening
SHIFT_HOURS = 8
MEAN_QUANTITY = 3.5


def work_instant(hours: float) -> datetime:
    """Map elapsed shift hours to wall time. A boundary denotes the next opening."""
    # Round once at datetime precision so an arrival never rounds up to 17:00.
    index, micros = divmod(round(hours * 3_600_000_000), SHIFT_HOURS * 3_600_000_000)
    weeks, weekday = divmod(index, 5)
    return EPOCH + timedelta(days=weeks * 7 + weekday, microseconds=micros)


def _item(rng: Random) -> dict:
    painted = rng.random() < 0.75
    return {
        "product_type": "chair",
        "dimensions_mm": {
            "width": rng.randrange(400, 601, 25),
            "height": rng.randrange(750, 1101, 25),
            "depth": rng.randrange(400, 601, 25),
        },
        "material": "solid_wood",
        "finish": "painted" if painted else "raw",
        "quantity": rng.randint(1, 6),
        "product_parameters": {
            "armrests": rng.choice((True, False)),
            "back_style": rng.choice(("slatted", "solid")),
        },
        "coating_min_drying_hours": rng.choice((24, 48)) if painted else 0,
        "color": None,
        "options": [],
    }


def generate(*, seed: int, load: float, count: int, warmup_days: int,
             capacity_per_day: float) -> list[dict]:
    """Return warm-up records followed by exactly count evaluated arrivals.

    The demand rate is a fraction of nominal units per shift. Arrival intervals
    and product choices use separate streams. Sharing a seed across disturbance
    settings gives both settings exactly the same synthetic input.
    """
    if type(seed) is not int:
        raise ValueError("An integer seed is required.")
    if type(count) is not int or count < 1 or type(warmup_days) is not int or warmup_days < 0:
        raise ValueError("Supply a positive order count and a nonnegative warm-up length.")
    if not 0 < load <= 1 or not isfinite(capacity_per_day) or capacity_per_day <= 0:
        raise ValueError("Load must be in (0, 1] and daily capacity must be positive and finite.")

    arrivals = Random(f"arrivals:{seed}")
    products = Random(f"products:{seed}")
    orders_per_hour = load * capacity_per_day / (MEAN_QUANTITY * SHIFT_HOURS)
    cutoff = work_instant(warmup_days * SHIFT_HOURS)
    result = []
    elapsed, evaluated = 0.0, 0
    while evaluated < count:
        elapsed += arrivals.expovariate(orders_per_hour)
        arrival = work_instant(elapsed)
        warmup = arrival < cutoff
        result.append({
            "id": f"SYN-{seed}-{len(result) + 1:06d}",
            "arrival": arrival,
            "item": _item(products),
            "warmup": warmup,
        })
        if not warmup:
            evaluated += 1
    return result
