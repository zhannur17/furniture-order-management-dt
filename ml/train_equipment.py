"""Fit equipment service minutes from the published simulation-input samples.

Run python train_equipment.py to fit from the included CSV. Supply
--workbook Raw_Data_for_Replication.xlsx to regenerate the CSV before fitting.
"""
import argparse
import csv
import hashlib
import json
import math
import string
from pathlib import Path
from statistics import mean
from xml.etree import ElementTree
from zipfile import ZipFile

import joblib
import sklearn
from sklearn.ensemble import RandomForestRegressor
from sklearn.feature_extraction import DictVectorizer
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "equipment_minutes.csv"
MODELS = ROOT / "models"
SOURCE = "https://doi.org/10.5281/zenodo.18778397"
WORKBOOK_SHA = "f6f789971a4ce21de0283e31192f4d6465664dbce72ec6707cc74f3ed5fde1a4"
SHEET = "Simulation_Input_Data"
COLUMNS = list(string.ascii_uppercase[2:]) + ["A" + c for c in string.ascii_uppercase[:14]]
DEVICES = {
    11: ("cutting", "band_saw"),
    12: ("cutting", "table_saw"),
    13: ("cutting", "miter_saw"),
    14: ("cutting", "planer"),
    # Row 15 is TSUP4, planer preparation, not another cutting device.
    16: ("assembly", "nail_gun_1"),
    17: ("assembly", "nail_gun_2"),
    18: ("painting", "spray_gun_1"),
    19: ("painting", "spray_gun_2"),
    20: ("painting", "spray_gun_3"),
}
LEGACY_CHAIR = {"cutting": .25, "assembly": 10 / 12, "painting": .25}


def extract(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != WORKBOOK_SHA:
        raise ValueError("Expected the original Zenodo 18778397 workbook. Check the SHA-256.")
    with ZipFile(path) as archive:
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet2.xml"))
    values = {c.get("r"): c.findtext("{*}v") for c in sheet.iterfind(".//{*}c")}
    records = []
    for row, (op, device) in DEVICES.items():
        if row == 15 or values[f"B{row}"] != "38":
            raise ValueError(f"Invalid service measurement row {row}")
        for sample, col in enumerate(COLUMNS, 1):
            cell = f"{col}{row}"
            if int(values[f"{col}9"]) != sample:
                raise ValueError(f"Unexpected measurement index at {col}9")
            records.append(dict(operation=op, device_id=device, sample_id=sample,
                                source_cell=f"{SHEET}!{cell}", minutes=values[cell]))
    with DATA.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def read_samples():
    with DATA.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    expected = {(op, device, sample, f"{SHEET}!{col}{row}")
                for row, (op, device) in DEVICES.items() if row != 15
                for sample, col in enumerate(COLUMNS, 1)}
    for r in rows:
        r["minutes"] = float(r["minutes"])
        r["sample_id"] = int(r["sample_id"])
        key = (r["operation"], r["device_id"], r["sample_id"], r["source_cell"])
        if key not in expected or not math.isfinite(r["minutes"]) or r["minutes"] <= 0:
            raise ValueError(f"Invalid or duplicate measurement {key}")
        expected.remove(key)
    if expected or len(rows) != 342:
        raise ValueError("Expected 38 samples for each of nine machines")
    return rows


def features(rows):
    return [{"operation": r["operation"], "device_id": r["device_id"]} for r in rows]


def fit(rows):
    return make_pipeline(DictVectorizer(sparse=False), RandomForestRegressor(
        n_estimators=200, random_state=42, n_jobs=1)).fit(features(rows), [r["minutes"] for r in rows])


def device_means(rows):
    return {device: mean(r["minutes"] for r in rows if r["device_id"] == device)
            for _, device in DEVICES.values()}


def legacy_minutes(rows):
    # Reproduce the previous deployment's full-workbook normalization, including
    # held-out columns. This diagnostic is separate from the train-only baseline.
    old = joblib.load(MODELS / "stage_duration_rf.joblib")["model"]
    prediction = old.predict([{"operation": op, "scenario": "before"} for op in LEGACY_CHAIR])
    nominal = {op: round(float(v), 6) * LEGACY_CHAIR[op]
               for op, v in zip(LEGACY_CHAIR, prediction)}
    full = device_means(rows)
    stage = {op: mean(full[d] for stage, d in DEVICES.values() if stage == op)
             for op in LEGACY_CHAIR}
    return {d: nominal[op] * full[d] / stage[op] for op, d in DEVICES.values()}


def train():
    rows = read_samples()
    training = [r for r in rows if r["sample_id"] <= 30]
    test = [r for r in rows if r["sample_id"] > 30]
    pred = fit(training).predict(features(test))
    baseline = device_means(training)
    legacy = legacy_minutes(rows)

    def scores(stage=None):
        indices = [i for i, r in enumerate(test) if stage is None or r["operation"] == stage]
        actual = [test[i]["minutes"] for i in indices]
        devices = [test[i]["device_id"] for i in indices]
        return {
            "observations": sum(stage is None or r["operation"] == stage for r in rows),
            "test_observations": len(indices),
            "test_mae_minutes": float(mean_absolute_error(actual, pred[indices])),
            "mean_mae_minutes": float(mean_absolute_error(actual, [baseline[d] for d in devices])),
            "legacy_mae_minutes": float(mean_absolute_error(actual, [legacy[d] for d in devices])),
        }

    model = fit(rows)
    devices = [{"operation": op, "device_id": device} for op, device in DEVICES.values()]
    metrics = {
        **scores(),
        "per_operation": {op: scores(op) for op in LEGACY_CHAIR},
        "training_observations": len(training),
        "split": "Group by measurement column across all devices. Train C:AF (1-30), test AG:AN (31-38). No timestamps supplied.",
        "baseline": "Mean per device on training columns only.",
        "legacy_comparison": "Diagnostic only. Previous before-scenario stage RF times adjusted for the reference armchair and device factors from all 38 columns, including test. This is not an independent benchmark.",
        "legacy_chair_factors": LEGACY_CHAIR,
        "source": SOURCE,
        "workbook_sha256": WORKBOOK_SHA,
        "data_sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
        "target": "Service minutes per source job. No product, order size or order completion labels.",
        "features": ["operation", "device_id"],
        "estimator": "RandomForestRegressor",
        "n_estimators": 200,
        "random_state": 42,
        "sklearn": sklearn.__version__,
        "refit_observations": len(rows),
        "refit_device_minutes": {d["device_id"]: float(p) for d, p in zip(devices, model.predict(devices))},
        "end_to_end_accuracy_verified": False,
    }
    joblib.dump({"model": model}, MODELS / "equipment_rf.joblib", compress=3)
    (MODELS / "equipment_metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", type=Path, help="Regenerate CSV from the original Zenodo workbook")
    args = parser.parse_args()
    if args.workbook:
        extract(args.workbook)
    train()
