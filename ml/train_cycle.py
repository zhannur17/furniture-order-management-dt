"""Fit a baseline-state, per-finished-unit time model from the audited VSM rows.

No scenario-after data, machine visits, synthetic jobs, promises or posting
gaps may enter the training target. Physical quantities become twin jobs.
"""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

import joblib
import sklearn
from sklearn.ensemble import RandomForestRegressor
from sklearn.feature_extraction import DictVectorizer
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "data/lead_time_pairs.csv"
OUT = ROOT / "models"
STAGES = ("cutting", "assembly", "puttying", "sanding", "painting", "drying", "packing")


def fit(rows):
    model = make_pipeline(DictVectorizer(sparse=False),
                          RandomForestRegressor(n_estimators=200, random_state=42, min_samples_leaf=2))
    return model.fit([{"operation": op} for op, _, _ in rows], [y for _, _, y in rows])


def train():
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    if digest != "615e24c7983cdb4c7448c815874402fceedb10f7b6ccf1f2d5a1a7953d561efb":
        raise ValueError("Unrecognized cycle data. Verify the source against the workbook before refitting.")
    with SOURCE.open(encoding="utf-8-sig", newline="") as f:
        rows = [(r["operation"], int(r["sample_id"]), float(r["before_minutes_per_unit"]))
                for r in csv.DictReader(f)]
    keys = {(s, i) for s in STAGES for i in range(1, 34)}
    if len(rows) != len(keys) or {(s, i) for s, i, _ in rows} != keys or not all(0 < y < float("inf") for _, _, y in rows):
        raise ValueError("Expected 33 complete positive baseline samples per operation")
    # Every operation with a given sample index stays on the same side.
    # The source does not publish order IDs or a temporal ordering.
    training = [r for r in rows if r[1] <= 25]
    test = [r for r in rows if r[1] > 25]
    forest = fit(training)
    prediction = forest.predict([{"operation": s} for s, _, _ in test])
    baseline = {s: mean(y for op, _, y in training if op == s) for s in STAGES}
    errors = defaultdict(list)
    for (s, _, y), value in zip(test, prediction, strict=True):
        errors[s].append((abs(float(value) - y), abs(baseline[s] - y)))
    final = fit(rows)
    fitted = dict(zip(STAGES, final.predict([{"operation": s} for s in STAGES]).tolist(), strict=True))
    stage = {}
    for s in STAGES:
        minutes = [y for op, _, y in rows if op == s]
        stage[s] = {"mean_minutes": mean(minutes), "prediction_minutes": fitted[s],
                    "service_cv": stdev(minutes) / mean(minutes),
                    "test_mae_minutes": mean(v for v, _ in errors[s]),
                    "mean_mae_minutes": mean(b for _, b in errors[s])}
    metrics = {
        "source": "https://doi.org/10.5281/zenodo.18778397", "source_range": "Lead_Time_Paired Data!B21:AH27",
        "data_sha256": digest, "target": "before_minutes_per_unit",
        "features": ["operation"], "model": "RandomForestRegressor", "sklearn": sklearn.__version__,
        "training_observations": len(training), "test_observations": len(test), "refit_observations": len(rows),
        "split": "Sample indices 1 to 25 train, 26 to 33 test. No timestamps or linked order IDs.",
        "test_mae_minutes": mean(e["test_mae_minutes"] for e in stage.values()),
        "mean_mae_minutes": mean(e["mean_mae_minutes"] for e in stage.values()),
        "per_operation": stage, "end_to_end_accuracy_verified": False,
    }
    OUT.mkdir(exist_ok=True)
    joblib.dump({"model": final}, OUT / "unit_cycle_rf.joblib", compress=3)
    (OUT / "unit_cycle_metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in metrics.items() if k != "per_operation"}))
    print(fitted)


if __name__ == "__main__":
    train()
