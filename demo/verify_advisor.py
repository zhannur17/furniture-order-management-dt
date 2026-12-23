"""Read-only checks for the running advisor site. Run with Python 3.11 or newer."""
from collections import defaultdict
import csv
from datetime import datetime, time, timedelta
from hashlib import sha256
from http.client import HTTPConnection
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    conn = HTTPConnection("127.0.0.1", 8090, timeout=45)
    try:
        conn.request("GET", path)
        result = conn.getresponse()
        assert result.status == 200, (path, result.status)
        body = result.read()
        return json.loads(body) if path.startswith("/api/") else body
    finally:
        conn.close()


def main():
    if not __debug__:
        raise RuntimeError("Enable Python assertions for these checks")
    assert read("/api/health")["status"] == "ok"
    assert b"Model research" in read("/ml/")
    assert b"Forecast comparison" in read("/defense/")
    for path in ("frontend/index.html", "frontend/overview.js", "frontend/production-view-3d.js",
                 "frontend/workshop-3d.js", "frontend/workshop-3d.css",
                 "frontend/workshop-state.js", "frontend/workshop-inspector.js",
                 "frontend/workshop-hall.js", "frontend/workshop-tools.js",
                 "frontend/workshop-finishing.js", "defense/index.html", "defense/evidence.js"):
        assert read("/" + path.removeprefix("frontend/")) == (ROOT / path).read_bytes(), path
    evidence = read("/defense/evidence.js").decode().split("const study = ", 1)[1]
    data = json.loads(evidence.strip().removesuffix(";"))
    for path, expected in data["provenance"].items():
        assert sha256((ROOT / path).read_bytes()).hexdigest() == expected, path
    assert data["folder"] in {"experiments/evidence-v4", "experiments/evidence-v4-full"}
    with (ROOT / data["folder"] / "summary.csv").open(encoding="utf-8-sig") as f:
        summary = list(csv.DictReader(f))
    assert len(summary) == 18
    for row in summary:
        score = data["scenarios"][row["scenario"]]["methods"][row["method"]]
        assert score == [float(row["mae_mean"]), float(row["on_time_share_mean"])]
    orders = read("/api/orders?limit=100&sort=created_at")["items"]
    examples = {order["customer"]: order["order_id"] for order in orders}
    assert len({examples["Demo - " + label] for label in ("Bulk estimate", "Painted chairs", "Unfinished chairs")}) == 3
    bulk = read("/api/orders/" + examples["Demo - Bulk estimate"])
    estimate = bulk["estimate"]
    assert estimate["method"] == "ml_simpy_hybrid"
    assert estimate["simulation"]["runs"] == (200 if estimate.get("p80") else 1)
    model_name = "unit_cycle_rf.joblib" if estimate["model_info"].get("forecast_version") == "chair-cycle-v4" else "stage_duration_rf.joblib"
    assert estimate["model_info"]["model_sha256"] == sha256((ROOT / "ml/models" / model_name).read_bytes()).hexdigest()
    hours, routes = defaultdict(float), defaultdict(list)
    stamp = datetime.fromisoformat
    for event in estimate["timeline"]:
        routes[event["unit"]].append(event)
        for segment in event["work_segments"]:
            start, end = stamp(segment["start"]), stamp(segment["finish"])
            assert start.weekday() < 5 and start.date() == end.date()
            assert time(9) <= start.time() < end.time() <= time(17)
            hours[segment["worker_id"], start.date()] += (end - start).total_seconds() / 3600
    assert set(routes) == set(range(1, 1001)) and max(hours.values()) <= 8.00001
    for route in routes.values():
        assert [e.get("phase", e["station"]) for e in route] == [
            "cutting", "assembly", "puttying", "sanding", "painting", "tunnel", "post_cure", "packing"]
        assert all(stamp(a["finish"]) <= stamp(b["start"]) for a, b in zip(route, route[1:]))
        assert stamp(route[6]["finish"]) - stamp(route[6]["start"]) >= timedelta(hours=48)
    last = max(stamp(seq[-1]["finish"]) for seq in routes.values())
    assert last == stamp(estimate["scheduled_completion"])
    assert last.date().isoformat() == (estimate.get("p80") or estimate["most_likely"])
    print("Web files, fitted model hash, 18 comparison rows and 1,000 chair routes verified.")
    print("Last packing", last.isoformat(), "Requested", bulk["requested_date"])
    print("Events", len(estimate["timeline"]), "Maximum hours per worker per day", round(max(hours.values()), 4))


if __name__ == "__main__":
    main()
