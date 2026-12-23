"""DIP-24/27. Refit in isolation and compare with the artifacts used by the API."""
from contextlib import redirect_stdout
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import train_cycle
import train_equipment

HERE = Path(__file__).resolve().parent


def inspect_input(name, feature, target, boundary):
    path = HERE/"data"/name
    with path.open(encoding="utf-8-sig", newline="") as f:
        data = list(csv.DictReader(f))
    keys = [(r[feature], int(r["sample_id"])) for r in data]
    assert len(set(keys)) == len(data)
    assert all(r[feature] and r["operation"] and 0 < float(r[target]) < math.inf for r in data)
    fit_ids = {i for _, i in keys if i <= boundary}
    test_ids = {i for _, i in keys if i > boundary}
    assert fit_ids and test_ids and fit_ids.isdisjoint(test_ids)
    return dict(file=name, sha256=sha256(path.read_bytes()).hexdigest(), observations=len(data),
                training=sum(i in fit_ids for _, i in keys), test=sum(i in test_ids for _, i in keys),
                duplicate_observation_keys=0, sample_index_overlap=0, target=target)


def verify():
    cycle = inspect_input("lead_time_pairs.csv", "operation", "before_minutes_per_unit", 25)
    devices = inspect_input("equipment_minutes.csv", "device_id", "minutes", 30)
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        # Read-only comparator used solely for the historical equipment metric.
        legacy = "stage_duration_rf.joblib"
        (folder/legacy).write_bytes((HERE/"models"/legacy).read_bytes())
        previous = train_cycle.OUT, train_equipment.MODELS
        try:
            train_cycle.OUT = train_equipment.MODELS = folder
            with redirect_stdout(io.StringIO()):
                train_cycle.train()
                train_equipment.train()
        finally:
            train_cycle.OUT, train_equipment.MODELS = previous
        for prefix, block in (("unit_cycle",cycle), ("equipment",devices)):
            model = prefix+"_rf.joblib"
            metrics = prefix+"_metrics.json"
            saved = HERE/"models"/model
            score = json.loads((folder/metrics).read_text(encoding="utf8"))
            baseline = json.loads((HERE/"models"/metrics).read_text(encoding="utf8"))
            assert score==baseline and score["data_sha256"]==block["sha256"]
            assert score["test_observations"]==block["test"]
            features = [{"operation":s} for s in train_cycle.STAGES] if prefix=="unit_cycle" else train_equipment.features(train_equipment.read_samples())
            original = joblib.load(saved)["model"].predict(features)
            repeated = joblib.load(folder/model)["model"].predict(features)
            assert (original==repeated).all()
            block.update(test_mae_minutes=score["test_mae_minutes"],mean_mae_minutes=score["mean_mae_minutes"],
                         artifact_sha256=sha256(saved.read_bytes()).hexdigest(),
                         identical_predictions=True, identical_metrics=True, identical_bytes=saved.read_bytes()==(folder/model).read_bytes())
    return {"unit_cycle":cycle, "equipment":devices, "source":"https://doi.org/10.5281/zenodo.18778397",
            "fit_includes_simulated_orders":False, "verified_full_order_forecasts":False}


if __name__=="__main__":
    record = verify()
    destination = HERE.parent/"docs/verification/ml-data-check.json"
    destination.parent.mkdir(exist_ok=True,parents=True)
    destination.write_text(json.dumps(record,indent=2)+"\n",encoding="utf8",newline="\n")
    print(record)
