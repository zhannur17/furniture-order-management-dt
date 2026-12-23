"""Read-only check of saved P80 dates against manager-reported final packing."""
from collections import Counter
from datetime import date, datetime, timezone

from sqlalchemy import select

from .db import Order
from .factory_twin import ZONE


def _local_time(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Event time needs an offset.")
    return stamp.astimezone(ZONE)


def _error_days(row, now):
    # Never substitute a customer deadline, a planned timeline or a status
    # update date for the forecast or actual final packing event.
    production = row.production
    if not isinstance(production, dict) or production.get("legacy_untracked"):
        return None
    if production.get("tracking_source") != "manual_manager_updates":
        return None
    stages = production.get("stages")
    if not isinstance(stages, list) or not stages:
        return None
    if any(not isinstance(s, dict) or s.get("status") != "completed" for s in stages):
        return None
    if stages[-1].get("stage") != "packing" or any(s.get("stage") == "packing" for s in stages[:-1]):
        return None
    confirmed = row.confirmed_at
    if not isinstance(confirmed, datetime):
        return None
    # SQLite drops the offset from the API's UTC confirmation column.
    if confirmed.tzinfo is None:
        confirmed = confirmed.replace(tzinfo=timezone.utc)
    try:
        issued = _local_time(row.issued_at)
        packed = _local_time(stages[-1].get("completed_at"))
        p80 = date.fromisoformat(row.p80)
        if p80.isoformat() != row.p80 or p80 < issued.date():
            return None
        if not issued <= confirmed < packed <= now:
            return None
    except (TypeError, ValueError, OverflowError):
        return None
    return (packed.date() - p80).days


def summarize_accuracy(rows, now):
    totals = {}
    excluded = 0
    for row in rows:
        error = _error_days(row, now)
        version = row.version or "legacy"
        if error is None or version not in ("chair-cycle-v4", "legacy"):
            excluded += 1
            continue
        counts = totals.setdefault(version, Counter())
        counts["sample_count"] += 1
        counts["absolute"] += abs(error)
        counts["signed"] += error
        counts["on_time"] += error <= 0
    groups = []
    for version, counts in sorted(totals.items()):
        n = counts["sample_count"]
        groups.append({
            "version": version,
            "sample_count": n,
            "mae_days": counts["absolute"] / n,
            "bias_days": counts["signed"] / n,
            "by_p80_fraction": counts["on_time"] / n,
        })
    return {"groups": groups, "excluded_completed": excluded}


def forecast_accuracy(session, now):
    # Project small fields only. Saved forecasts can contain several thousand
    # per-unit timeline entries, none of which is evidence of actual packing.
    query = select(
        Order.confirmed_at, Order.production,
        Order.estimate["p80"].as_string().label("p80"),
        Order.estimate["simulation"]["factory_state_time"].as_string().label("issued_at"),
        Order.estimate["model_info"]["forecast_version"].as_string().label("version"),
    ).where(Order.status == "completed").execution_options(yield_per=500)
    return summarize_accuracy(session.execute(query), now)
