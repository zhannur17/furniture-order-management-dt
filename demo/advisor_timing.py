"""Time repeated 200-trial requests for one fixed order.

Run from the project root with the backend dependencies installed:
    python demo/advisor_timing.py
    python demo/advisor_timing.py --output timing.json

The timer includes the first model load and all predictions and schedules.
It excludes interpreter startup, input preparation, HTTP and database activity.
"""
import argparse
from datetime import date, datetime
import json
from pathlib import Path
import platform
import statistics
import sys
from time import perf_counter

sys.dont_write_bytecode = True
CALLS = 10


def benchmark(root):
    sys.path.insert(0, str(root / "backend"))
    from app.estimation import build_estimate
    from app.factory_twin import ZONE
    from app.reference_profile import reference_profile
    from app.schemas import Customer, Item, OrderInput

    arrival = datetime(2026, 12, 18, 9, tzinfo=ZONE)
    profile = reference_profile()
    item = Item(
        product_type="chair", quantity=1, material="solid_wood", finish="painted",
        dimensions_mm={"width": 450, "height": 650, "depth": 700},
        product_parameters={"back_style": "solid", "armrests": True},
        coating_min_drying_hours=48,
    )
    # This offline fixture replays a fixed historical date. Request-time
    # validation against today's UTC date is deliberately outside the timer.
    order = OrderInput.model_construct(
        customer=Customer(name="Timing fixture"), items=[item],
        requested_date=date(2027, 2, 3), allow_backorder=False,
    )
    elapsed, results = [], []
    start = perf_counter()
    for _ in range(CALLS):
        t0 = perf_counter()
        result, _comparison = build_estimate(order, [], arrival, resources=profile)
        elapsed.append(perf_counter() - t0)
        results.append(result)
    total = perf_counter() - start

    for result in results:
        if not (result.method == "ml_simpy_hybrid"
                and result.model_info["model"] == "RandomForestRegressor"
                and result.simulation.engine.startswith("SimPy")
                and result.simulation.runs == 200
                and result.simulation.factory_state_time == arrival
                and result.scheduled_completion is not None
                and result.p80 == result.scheduled_completion.date()
                and result.production_summary["units"] == 1
                and result.production_summary["active_orders_ahead"] == 0):
            raise RuntimeError("An estimate failed the model, order or schedule checks.")
    finishes = {r.scheduled_completion.isoformat() for r in results}
    if len(finishes) != 1:
        raise RuntimeError("The same order produced different completion timestamps.")
    first = results[0]
    return {
        "scope": "Local sequential build_estimate calls with a fixed empty queue",
        "python": platform.python_version(),
        "platform": platform.system(),
        "arrival": arrival.isoformat(),
        "order": order.model_dump(mode="json"),
        "profile": profile["profile_id"],
        "profile_digest": profile["profile_digest"],
        "engine": first.simulation.engine,
        "mode": first.simulation.mode,
        "model": first.model_info["model"],
        "model_sha256": first.model_info["model_sha256"],
        "calls": len(results),
        "schedules_per_call": first.simulation.runs,
        "total_simpy_schedules": sum(r.simulation.runs for r in results),
        "identical_completion_timestamps": True,
        "last_packing": first.scheduled_completion.isoformat(),
        "cold_first_call_seconds": round(elapsed[0], 6),
        "warm_median_seconds": round(statistics.median(elapsed[1:]), 6),
        "total_wall_seconds": round(total, 6),
        "slowest_request_seconds": max(elapsed),
        "requests_within_ten_seconds": sum(value <= 10 for value in elapsed),
        "single_http_request_with_200_runs_verified": False,
        "p80": first.p80.isoformat(),
        "p80_interval": [day.isoformat() for day in first.simulation.p80_interval_days],
        "completion_counts": {day.isoformat(): n for day, n in first.simulation.completion_counts.items()},
        "limitations": [
            "The timer includes first model load. Input preparation, network and database work are excluded.",
            "All requests use the same random streams for one painted chair with an empty queue.",
            "Use backend/tests/run_http.py --benchmark to include persistence and HTTP.",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, help="Optional JSON evidence path")
    args = parser.parse_args()
    encoded = json.dumps(benchmark(args.root.resolve()), indent=2, allow_nan=False)
    if args.output:
        args.output.write_text(encoded + "\n", encoding="utf-8")
    print(encoded)
