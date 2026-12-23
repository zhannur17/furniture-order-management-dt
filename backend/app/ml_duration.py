"""Use the fitted operation regressor as the duration provider for the twin.

No retraining, synthetic targets or silent fallback. Product workload factors
are explicit prototype engineering rules, kept separate from learned effects.
"""
from functools import lru_cache
from pathlib import Path
from statistics import mean
import hashlib
import json
import math

import joblib
from .technology import construction

ML_ROOT = Path(__file__).resolve().parents[2] / 'ml'
ROUTE = ('cutting','assembly','puttying','sanding','painting','drying','packing')
SCENARIO = 'before'
COATING_MINIMUM_HOURS = {'painted':48.0,'veneer':24.0,'raw':0.0,'laminated':0.0}

class ModelUnavailable(Exception):
    pass

@lru_cache(maxsize=1)
def model_bundle():
    path=ML_ROOT/'models/stage_duration_rf.joblib'
    try:
        bundle=joblib.load(path)
        metrics=json.loads((ML_ROOT/'models/metrics.json').read_text(encoding='utf8'))['stage_model']
        return bundle,hashlib.sha256(path.read_bytes()).hexdigest(),metrics
    except Exception as exc:
        raise ModelUnavailable('The fitted duration model is unavailable. No estimate was calculated.') from exc

def learned_durations():
    bundle,fingerprint,metrics=model_bundle()
    try:
        values=bundle['model'].predict([{'operation':op,'scenario':SCENARIO} for op in ROUTE])
        # Parallel tree summation may vary at the last floating-point bit.
        minutes={op:round(float(value),6) for op,value in zip(ROUTE,values)}
        if len(minutes)!=len(ROUTE) or any(not math.isfinite(v) or v<=0 for v in minutes.values()):
            raise ValueError('Nonpositive or nonfinite learned duration')
    except Exception as exc:
        raise ModelUnavailable('The model could not predict operation durations. No estimate was calculated.') from exc
    return minutes,{
        'model':'RandomForestRegressor','model_sha256':fingerprint,
        'training_source':'https://zenodo.org/records/18778397',
        'training_pairs':231,'fitted_observations':462,'scenario':SCENARIO,
        'learned_features':['operation','scenario'],
        'stage_predictions_minutes':minutes,'validation_mae_minutes':metrics['rf_mae_minutes'],
        'baseline_mae_minutes':metrics['group_mean_mae_minutes'],
        'coverage':'Transferred operation-time prototype, not validated for each catalog product',
        'end_to_end_accuracy_verified':False,
        'limitations':[
            'Product type, dimensions and configuration are handled by separate technology rules; their factors were not learned by the model or calibrated to the workshop.',
            'Source operation time is used as a service-time proxy; original measurements may include waiting.',
            'The finish determines the route and configured drying minimum; the model does not verify physical coating dryness.',
            'The complete pipeline has not been validated on actual full orders. This is an experimental estimate without a date guarantee.',
            'Manually completed stages are removed from the queue; partial progress of an active operation is not measured.'
        ]}

@lru_cache(maxsize=1)
def _unit_cycle():
    path = ML_ROOT / "models/unit_cycle_rf.joblib"
    try:
        model = joblib.load(path)["model"]
        metrics = json.loads((ML_ROOT / "models/unit_cycle_metrics.json").read_text(encoding="utf8"))
        predictions = model.predict([{"operation": s} for s in ROUTE])
        minutes = dict(zip(ROUTE, map(float, predictions), strict=True))
        evidence = metrics["per_operation"]
        if any(not math.isfinite(v) or v <= 0 or not math.isclose(
                v, evidence[s]["prediction_minutes"], rel_tol=1e-7) for s, v in minutes.items()):
            raise ValueError("Cycle model and evaluation disagree")
        return minutes, {
            "model": metrics["model"], "model_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "training_source": metrics["source"], "training_range": metrics["source_range"],
            "fitted_observations": metrics["refit_observations"], "scenario": SCENARIO,
            "learned_features": metrics["features"], "stage_predictions_minutes": minutes,
            "validation_mae_minutes": metrics["test_mae_minutes"],
            "baseline_mae_minutes": metrics["mean_mae_minutes"],
            "test_observations": metrics["test_observations"],
            "stage_cv": {s: evidence[s]["service_cv"] for s in ROUTE},
            "coverage": "Baseline per-unit cycles from mixed furniture. No order dates or dimensions in training.",
            "end_to_end_accuracy_verified": False,
            "limitations": [
                "Workload and transfer rules are engineering assumptions. Product effects are uncalibrated.",
                "Machine timings only adjust relative speeds. Queue waits are scheduled separately.",
                "A coating hold is a planning minimum. Verify the actual finish and holding space.",
                "Completed stages leave the queue. Partial progress within a stage is unknown.",
                "No matched full-order records establish P80 coverage at this factory."
            ],
        }
    except Exception as exc:
        raise ModelUnavailable("The per-unit cycle model or its validation data is unavailable.") from exc


def cycle_durations():
    from copy import deepcopy
    return deepcopy(_unit_cycle())


@lru_cache(maxsize=1)
def equipment_durations():
    """Per-machine service predictions for the published workshop only."""
    from .reference_profile import reference_profile

    path = ML_ROOT / "models/equipment_rf.joblib"
    try:
        model = joblib.load(path)["model"]
        metrics = json.loads((ML_ROOT / "models/equipment_metrics.json").read_text(encoding="utf8"))
        groups = reference_profile()["machine_groups"]
        rows = [{"operation": s, "device_id": d["id"]} for s, group in groups.items() for d in group]
        predictions = model.predict(rows)
        by_device = {r["device_id"]: float(v) for r, v in zip(rows, predictions, strict=True)}
        expected = metrics["refit_device_minutes"]
        # Reject unseen categories and mismatched artifacts instead of silently
        # accepting DictVectorizer's zero vector for an unknown machine.
        if by_device.keys() != expected.keys() or any(
            not math.isfinite(v) or v <= 0 or not math.isclose(v, expected[key], rel_tol=1e-7)
            for key, v in by_device.items()
        ):
            raise ValueError("Invalid equipment predictions")
        means = {s: mean(by_device[d["id"]] for d in group) for s, group in groups.items()}
        factors = {s: {d["id"]: by_device[d["id"]] / means[s] for d in group}
                   for s, group in groups.items()}
        info = {
            "model": metrics["estimator"], "model_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "training_source": metrics["source"], "learned_features": metrics["features"],
            "fitted_observations": metrics["observations"], "test_observations": metrics["test_observations"],
            "validation_mae_minutes": metrics["test_mae_minutes"], "baseline_mae_minutes": metrics["mean_mae_minutes"],
            "stage_means_minutes": means, "device_minutes": by_device,
            "coverage": "Relative speed of known machines only. Machine visits do not replace full unit cycles.",
            "end_to_end_accuracy_verified": False,
        }
        return means, factors, info
    except Exception as exc:
        raise ModelUnavailable("The equipment model or its reference measurements are unavailable.") from exc


def unit_hours(item,minutes, *, study_chair=False):
    profile=construction(item, study_chair=study_chair)
    hours={stage:minutes[stage]/60*profile['workload_factors'][stage] for stage in ROUTE}
    configured=item.get('coating_min_drying_hours')
    minimum=COATING_MINIMUM_HOURS[item['finish']] if configured is None else float(configured)
    if minimum:
        hours['drying']=max(hours['drying'],minimum)
    else:
        for stage in ('puttying','sanding','painting','drying'):hours[stage]=0.0
    return hours
