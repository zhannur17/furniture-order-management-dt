"""DIP-27. Check the operation regressor without changing any deployed artifact."""
import csv
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.model_selection import GroupKFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml"))
from train import forest


def compare():
    data = ROOT / "ml/data/lead_time_pairs.csv"
    metrics = json.loads((ROOT / "ml/models/metrics.json").read_text(encoding="utf8"))
    if sha256(data.read_bytes()).hexdigest() != metrics["data_sha256"][data.name]:
        raise ValueError("Data differ from those used to train the deployed estimator.")
    with data.open(encoding="utf-8-sig") as source:
        observations = [
            (row["operation"], scenario, row["sample_id"], float(row[scenario + "_minutes_per_unit"]))
            for row in csv.DictReader(source) for scenario in ("before", "after")
        ]
    x = [{"operation": op, "scenario": scenario} for op, scenario, _, _ in observations]
    y = np.array([minutes for _, _, _, minutes in observations])
    groups = np.array([key for _, _, key, _ in observations])
    errors = defaultdict(list)
    for fit, check in GroupKFold(n_splits=5).split(x, y, groups):
        if set(groups[fit]) & set(groups[check]):
            raise RuntimeError("A sample group leaked into a validation fold.")
        train_groups = defaultdict(list)
        for i in fit:
            train_groups[observations[i][:2]].append(y[i])
        model = forest().fit([x[i] for i in fit], y[fit])
        for i, guess in zip(check, model.predict([x[i] for i in check])):
            op, scenario = observations[i][:2]
            baseline = np.mean(train_groups[op, scenario])
            record = (abs(y[i] - guess), abs(y[i] - baseline))
            errors["all"].append(record)
            errors[op].append(record)
            if op != "drying":
                errors["active"].append(record)
    if len(errors["all"]) != len(y):
        raise RuntimeError("Incomplete out-of-fold coverage.")
    print(f"{len(set(groups))} sample groups, 5 folds")
    print("operation,observations,rf_mae_minutes,group_mean_mae_minutes")
    for key, values in sorted(errors.items()):
        rf, mean = np.mean(values, axis=0)
        print(f"{key},{len(values)},{rf:.4f},{mean:.4f}")


if __name__ == "__main__":
    compare()
