"""Build the local defense snapshot directly from audited files, without network I/O."""
import argparse
import csv
import json
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def snapshot(folder):
    sources = {}

    def read(path):
        data = path.read_bytes()
        sources[path.relative_to(ROOT).as_posix()] = sha256(data).hexdigest()
        return data.decode("utf-8-sig")

    def rows(name):
        return list(csv.DictReader(read(folder / name).splitlines()))

    run = json.loads(read(folder / "run.json"))
    result = json.loads(read(folder / "decisions.json"))
    if run["training"] or run["mode"] not in ("full", "sample") or run["design"]["trials"] != 200:
        raise ValueError("Use a completed v4 study.")
    for name, expected in (("ml/models/unit_cycle_rf.joblib","model_sha256"),
                           ("ml/models/equipment_rf.joblib","equipment_sha256"),
                           ("emulator/upc_chairs.json","inputs_sha256")):
        if sha256((ROOT/name).read_bytes()).hexdigest() != run[expected]:
            raise ValueError("Input drift: " + name)
    models = json.loads(read(ROOT/"ml/models/unit_cycle_metrics.json"))
    timing = json.loads(read(ROOT/"docs/verification/http.json"))
    calibration = json.loads(read(ROOT/"experiments"/("calibration-v4-"+run["mode"]+".json")))
    assert calibration["synthetic"] and calibration["input_sha256"] == sha256((folder/"inputs.csv").read_bytes()).hexdigest()
    cases = len(run["positions"])
    levels = {h:result[h]["supported_count"] for h in ("H1","H2")}
    scenarios = {}
    for load, value in run["design"]["loads"].items():
        for difficulty in run["design"]["disturbances"]:
            key = load+"_"+difficulty
            scenarios[key] = dict(load=round(100*value), disruptions=difficulty, methods={}, policies={})
    for row in rows("summary.csv"):
        assert int(row["replications"]) == 30
        scenarios[row["scenario"]]["methods"][row["method"]] = [
            float(row["mae_mean"]),float(row["on_time_share_mean"])]
    for row in rows("coverage.csv"):
        assert int(row["orders"]) == cases * 30
        scenarios[row["scenario"]]["policies"][row["policy"]] = [
            float(row["mae_calendar_days"]),float(row["on_time_share"])]
    # Same predeclared position for each scenario. Never choose by observed error.
    for row in rows("inputs.csv"):
        if row["replication"]=="1" and row["position"]=="110":
            item = json.loads(row["item"])
            scenarios[row["scenario"]]["example"] = dict(
                quantity=item["quantity"], finish=item["finish"], queue=int(row["queued_orders"]),
                accepted=row["accepted"][:10], actual=row["actual_date"], order_id=row["order_id"])
    for row in rows("orders.csv"):
        if row["replication"]=="1" and row["position"]=="110":
            example = scenarios[row["scenario"]]["example"]
            assert row["order_id"]==example["order_id"] and row["actual_date"]==example["actual"]
            example[row["method"]]=row["predicted_date"]
    assert all({"twin","B1","B2"} <= s["example"].keys() for s in scenarios.values())
    assert all(set(s["methods"]) == {"twin","B1","B2"} and set(s["policies"]) == {"mean","p80","p90"}
               and abs(s["policies"]["p80"][1]-s["methods"]["twin"][1]) < 1e-8 for s in scenarios.values())
    assert len(scenarios)==6 and result["orders_per_method"] == 6*30*cases
    assert result["full_design"] == (run["mode"] == "full")
    grid = list(csv.DictReader(read(ROOT/"docs/verification/catalog.csv").splitlines()))
    assert len(grid)==40 and len({row["product"] for row in grid})==10
    return dict(provenance=sources, folder=folder.relative_to(ROOT).as_posix(), scenarios=scenarios,
                paired=30, cases=cases, levels=levels, complete=result["full_design"], latency=timing,
                calibration=dict(days=calibration["buffer_calendar_days"], **calibration["holdout_only"]),
                precision_pass=sum(row["under_half_day"]=="True" for row in grid), checked=len(grid),
                stage=dict(test_observations=models["test_observations"],rf_mae_minutes=models["test_mae_minutes"],
                           group_mean_mae_minutes=models["mean_mae_minutes"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",default="experiments/evidence-v4-full")
    current=snapshot(ROOT/parser.parse_args().folder)
    (ROOT/"defense/evidence.js").write_text(
        "// Generated offline from the listed study files.\nconst study = "+json.dumps(current, indent=2)+";\n",
        encoding="utf8", newline="\n")
    print(current["folder"], current["levels"], current["cases"]*180, "orders")
