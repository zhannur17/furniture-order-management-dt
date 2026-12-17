"""Timings for independent requests to the disposable server in run_http.py."""
import json
import sys
from datetime import datetime, timedelta, UTC
from pathlib import Path
from statistics import fmean
from time import perf_counter
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.generator import generate


def benchmark(base):
    def post(path, payload):
        request = Request(base + path, method="POST", data=json.dumps(payload).encode(),
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=120) as response:
            return json.load(response)

    post("/factory/profiles/wooden-chair-reference-v1/activate", {})
    orders = generate(seed=180012, count=200, load=.85, warmup_days=0, capacity_per_day=29.92207792207792)
    requested = (datetime.now(UTC).date() + timedelta(days=180)).isoformat()
    def quote(item):
        request = {"customer": {"name": "Synthetic latency check"}, "requested_date": requested,
                   "items": [item]}
        start = perf_counter()
        reply = post("/orders/estimate", request)
        elapsed = perf_counter() - start
        estimate = reply["estimate"]
        if not (reply["status"] == "estimated" and estimate["method"] == "ml_simpy_hybrid"
                and estimate["simulation"]["runs"] == 1 and estimate["most_likely"]
                and estimate["production_summary"]["units"] == item["quantity"]):
            raise RuntimeError("Incomplete benchmark quote")
        return elapsed, estimate["simulation"]["duration_seconds"]

    samples = [quote(order["item"]) for order in orders]
    bulk = quote(dict(orders[0]["item"], quantity=1000, finish="painted", coating_min_drying_hours=48))
    wall, model = zip(*samples)
    return {"requests": len(wall), "scope": "Loopback HTTP including persistence and JSON decoding, empty confirmed queue",
            "units_per_order": "1 to 6", "simulations_per_request": 1, "first_seconds": wall[0],
            "mean_seconds": fmean(wall), "p95_seconds": sorted(wall)[189], "max_seconds": max(wall),
            "http_total_seconds": sum(wall), "reported_estimator_total_seconds": sum(model),
            "share_within_ten_seconds": fmean(t <= 10 for t in wall),
            "separate_1000_painted_chairs_seconds": bulk[0]}
