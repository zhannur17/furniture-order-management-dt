"""DIP-32. Exploratory control for the RF contribution, holding the scheduler fixed.

Use the same 110th order as the sensitivity study. The control substitutes
arithmetic means for both learned time inputs before any simulation.
"""
import csv
from datetime import date, datetime
import json
from statistics import fmean

from .v4 import ROOT, DESIGN, RUNS, ForecastTrials, _jobs, fitted, observations, stream, summarize


def inputs(config):
    with (ROOT/"ml/data/lead_time_pairs.csv").open(encoding="utf-8-sig") as f:
        cycles = list(csv.DictReader(f))
    with (ROOT/"ml/data/equipment_minutes.csv").open(encoding="utf-8-sig") as f:
        machines = list(csv.DictReader(f))
    means = {s:fmean(float(r["before_minutes_per_unit"]) for r in cycles if r["operation"]==s)
             for s in {r["operation"] for r in cycles}}
    factors = {}
    for stage, group in config["machine_groups"].items():
        devices = {device["id"]:fmean(float(r["minutes"]) for r in machines
                   if r["device_id"]==device["id"] and r["operation"]==stage) for device in group}
        avg = fmean(devices.values())
        factors[stage] = {name:value/avg for name,value in devices.items()}
    return means, factors


def control(item, queue, now, parameters):
    config, _, model = fitted()
    means, factors = parameters
    jobs = _jobs([item], queue, now, means, 0, config)
    for job in jobs:
        if "equipment_factors" in job:
            job["equipment_factors"] = factors
    trials = ForecastTrials(jobs, len(queue), now, config, stage_cv=model["stage_cv"])
    return summarize([trials.score(i)[0] for i in range(RUNS)], date.max)[1]["p80"]


def evaluate():
    params = inputs(fitted()[0])
    with (ROOT/"experiments/evidence-v4/inputs.csv").open(encoding="utf-8-sig") as f:
        saved = [r for r in csv.DictReader(f) if int(r["position"]) == DESIGN["sensitivity_position"]]
    assert len(saved)==180 and len({(r["scenario"],r["replication"]) for r in saved}) == 180
    rows = []
    for row in saved:
        level, disturbance = row["scenario"].split("_")
        orders, actual, _, _ = stream(level, disturbance, int(row["replication"]))
        queue = []
        for old in orders:
            if old["id"]==row["order_id"]:
                current = old
                break
            observed = observations(old["item"], actual[old["id"]]["units"],
                                    datetime.fromisoformat(row["accepted"]))
            if observed is not None:
                queue.append(observed)
        else:
            raise ValueError("Study position missing")
        assert len(queue)==int(row["queued_orders"]) and current["arrival"].isoformat()==row["accepted"]
        assert json.loads(row["item"])==current["item"]
        alternative = control(current["item"],queue,current["arrival"],params)
        packed = actual[current["id"]]["finish"].date()
        assert str(packed)==row["actual_date"]
        paired = date.fromisoformat(row["p80"])
        rows.append(dict(scenario=row["scenario"], replication=int(row["replication"]),
                         order_id=current["id"], actual=str(packed), rf=str(paired), mean=str(alternative),
                         rf_error=(paired-packed).days, mean_error=(alternative-packed).days))
    metrics = {"cases":len(rows), "same_date":sum(r["rf"]==r["mean"] for r in rows),
               "trials_per_case":RUNS, "position":DESIGN["sensitivity_position"],
               "labels":"independent_emulator", "exploratory":True}
    for key in ("rf","mean"):
        vals = [r[key+"_error"] for r in rows]
        metrics[key] = dict(mae_calendar_days=fmean(map(abs,vals)), coverage=fmean(v>=0 for v in vals))
    return {"summary":metrics,"pairs":rows}


if __name__=="__main__":
    result = evaluate()
    (ROOT/"experiments/ablation-v4.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8",newline="\n")
    print(result["summary"])
