"""Anonymized local replays for the evaluation chapter. No database or web writes."""
import json
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.estimation import _jobs, build_estimate
from app.forecast_runs import ForecastTrials, Conditions
from app.ml_duration import cycle_durations
from app.reference_profile import reference_profile
from app.schemas import OrderInput
from app.work_calendar import holiday_dates
from test_catalog_workload import tables
from test_chair_equipment import chair

START = datetime.fromisoformat("2026-12-23T15:54:17.118421+05:00")
TABLE_START = datetime.fromisoformat("2026-12-22T20:38:27.906299+05:00")
QUEUE = [[dict(chair(4, coating_min_drying_hours=48), _completed_stages=["cutting", "assembly", "puttying"])],
         [chair(2, finish="raw", coating_min_drying_hours=0)]]
TARGET = chair(100, dimensions_mm={"width": 500, "height": 800, "depth": 350})


def quote(item, when=START, queue=QUEUE):
    order = OrderInput(customer={"name": "Evaluation fixture"}, requested_date="2099-01-01", items=[item])
    est, _ = build_estimate(order, queue, when, resources=reference_profile())
    occupied = Counter()
    packed = set()
    for op in est.timeline:
        if op["station"] == "packing":
            packed.add(op["unit"])
        if not op["passive"] and op.get("records_batch_work", True):
            occupied[op["station"]] += op["hours"]
        for seg in op["work_segments"]:
            day = datetime.fromisoformat(seg["start"]).date()
            assert day.weekday() < 5 and day not in holiday_dates()
    assert len(packed) == item["quantity"] and est.simulation.runs == 200
    return {"quantity": len(packed), "start": when.isoformat(), "backlog_units": est.model_info["backlog_units"],
            "p80": str(est.p80), "last_pack": est.scheduled_completion.isoformat(),
            "counts": {str(k): v for k, v in sorted(est.simulation.completion_counts.items())},
            "interval": list(map(str, est.simulation.p80_interval_days)),
            "occupied_hours": {k: round(v, 2) for k, v in occupied.items()},
            "peak_hold": est.production_summary["required_peak_holding_units"]}


def sensitivity(station=None, use_plan_cv=False, cycle_factor=1.0):
    config = reference_profile()
    minutes, model = cycle_durations()
    # The parameter error study varies active operation times together.
    # Physical drying, roster, queue and stochastic streams remain fixed.
    for stage in minutes:
        if stage != "drying":
            minutes[stage] *= cycle_factor
    jobs = _jobs([TARGET], QUEUE, START, minutes, 0, config)
    trials = ForecastTrials(jobs, len(QUEUE), START, config, conditions=Conditions(),
                            stage_cv=None if use_plan_cv else model["stage_cv"])
    if station:
        # Keep the identical routing and vary only the number of workers.
        trials.config["stations"][station]["workers"] = 1
        trials.workers[station] = 1
    _, _, dates, counts = trials.forecast(date(2099, 1, 1))
    return {"p80": str(dates["p80"]), "runs": counts["runs"]}


if __name__ == "__main__":
    print(json.dumps({
        "description": "Conditional production schedules for verification only. No training labels.",
        "chair_inputs": TARGET, "table_inputs": tables().model_dump(), "queue": QUEUE,
        "one_hundred": quote(TARGET), "empty_queue": quote(TARGET, queue=[]),
        "one_cutter": sensitivity("cutting"), "one_painter": sensitivity("painting"),
        "verification_plan_cv": sensitivity(use_plan_cv=True),
        "cycle_error_percent": {str(k): sensitivity(cycle_factor=1 + k / 100)
                                for k in (-30, -20, -10, 10, 20, 30)},
        "seven_tables": quote(tables().model_dump(), TABLE_START),
        "one_thousand": quote(dict(TARGET, quantity=1000)),
    }, indent=2))
