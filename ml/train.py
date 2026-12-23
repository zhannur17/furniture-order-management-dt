"""Train two experimental furniture regressors; never synthesize order targets."""
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.feature_extraction import DictVectorizer
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parent


def forest():
    return make_pipeline(DictVectorizer(sparse=False), RandomForestRegressor(
        n_estimators=200, max_depth=6, min_samples_leaf=2, random_state=42, n_jobs=2))


def order_features(item, quantity_source_units, start):
    return {'item': item.strip().lower(), 'quantity_source_units': float(quantity_source_units),
            'start_month': start.month, 'start_weekday': start.weekday()}


def read(name):
    with (ROOT/'data'/name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write_csv(name, rows):
    with (ROOT/'models'/name).open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def train():
    out = ROOT/'models'; out.mkdir(exist_ok=True)
    stage_rows = []
    for row in read('lead_time_pairs.csv'):
        for scenario in ('before', 'after'):
            stage_rows.append({'operation': row['operation'], 'scenario': scenario,
                               'sample_id': row['sample_id'],
                               'minutes': float(row[scenario+'_minutes_per_unit'])})
    x = [{'operation': r['operation'], 'scenario': r['scenario']} for r in stage_rows]
    y = np.array([r['minutes'] for r in stage_rows])
    groups = [r['sample_id'] for r in stage_rows]
    train_idx, test_idx = next(GroupShuffleSplit(n_splits=1, test_size=.25, random_state=42).split(x,y,groups))
    assert not set(groups[i] for i in train_idx) & set(groups[i] for i in test_idx)
    stage_model = forest().fit([x[i] for i in train_idx], y[train_idx])
    pred = stage_model.predict([x[i] for i in test_idx])
    means = defaultdict(list)
    for i in train_idx: means[(stage_rows[i]['operation'],stage_rows[i]['scenario'])].append(y[i])
    baseline = np.array([np.mean(means[(stage_rows[i]['operation'],stage_rows[i]['scenario'])]) for i in test_idx])
    stage_metrics = {'training_observations':len(train_idx), 'test_observations':len(test_idx),
                     'source_paired_rows':231, 'expanded_observations':len(stage_rows),
                     'rf_mae_minutes':float(mean_absolute_error(y[test_idx],pred)),
                     'group_mean_mae_minutes':float(mean_absolute_error(y[test_idx],baseline)),
                     'per_operation':{}}
    for op in sorted({r['operation'] for r in stage_rows}):
        mask = np.array([stage_rows[i]['operation']==op for i in test_idx])
        stage_metrics['per_operation'][op] = {
            'test_n':int(mask.sum()),'rf_mae_minutes':float(mean_absolute_error(y[test_idx][mask],pred[mask])),
            'group_mean_mae_minutes':float(mean_absolute_error(y[test_idx][mask],baseline[mask]))}
    write_csv('stage_holdout_predictions.csv', [dict(stage_rows[i],prediction_minutes=float(p),
              baseline_minutes=float(b)) for i,p,b in zip(test_idx,pred,baseline)])
    held_out=set(test_idx)
    write_csv('stage_training_split.csv',[dict(r,split='test' if i in held_out else 'train') for i,r in enumerate(stage_rows)])
    stage_model.fit(x,y)
    joblib.dump({'model':stage_model,'operations':sorted({r['operation'] for r in stage_rows}),
                 'scenarios':['before','after'],'target':'source stage lead time, minutes per unit',
                 'label_scope':'Not verified pure machine service time; no product/material/dimension features.'},out/'stage_duration_rf.joblib')

    raw_orders = read('order_paths.csv')
    eligible = [r for r in raw_orders if r['sales_order'].startswith(('SSO-','SOJ-'))]
    cutoff = '2023-06-01'
    training = [r for r in eligible if r['last_packing_posting'] < cutoff]
    testing = [r for r in eligible if r['first_machining_posting'] >= cutoff]
    assert not {r['sales_order'] for r in training} & {r['sales_order'] for r in testing}
    def features(rows):
        return [order_features(r['item'], r['quantity_min'], datetime.fromisoformat(r['first_machining_posting'])) for r in rows]
    def targets(rows): return np.array([float(r['observed_days_machining_to_packing']) for r in rows])
    order_model = forest().fit(features(training),targets(training))
    forecast = order_model.predict(features(testing))
    baseline_days = float(np.median(targets(training)))
    order_metrics = {'eligible_production_orders':len(eligible), 'excluded_internal_records':len(raw_orders)-len(eligible),
                     'chronological_cutoff':cutoff,'train_completed_before_cutoff':len(training),
                     'test_started_on_or_after_cutoff':len(testing),
                     'purged_orders_spanning_cutoff':len(eligible)-len(training)-len(testing),
                     'shared_sales_orders':0,'rf_mae_calendar_days':float(mean_absolute_error(targets(testing),forecast)),
                     'training_median_baseline_days':baseline_days,
                     'median_baseline_mae_calendar_days':float(mean_absolute_error(targets(testing),np.full(len(testing),baseline_days))),
                     'unseen_test_item_types':sorted(set(r['item'] for r in testing)-set(r['item'] for r in training)),
                     'target':'First machining posting to last packing posting for one production item/batch; not full customer delivery.',
                     'drying_observability':'No separate drying events; paint-to-pack gaps are NOT drying labels.',
                     'validation_status':'Experimental: seven test cases, no reliable generalization claim.'}
    write_csv('order_holdout_predictions.csv',[dict(r,prediction_days=float(p),baseline_days=baseline_days) for r,p in zip(testing,forecast)])
    joblib.dump({'model':order_model,'fit_role':'chronological evaluation model','metrics':order_metrics},out/'order_leadtime_rf_evaluation.joblib')
    order_model.fit(features(eligible),targets(eligible))
    joblib.dump({'model':order_model,'supported_items':sorted({r['item'] for r in eligible}),
                 'quantity_source_range':[min(float(r['quantity_min']) for r in eligible),max(float(r['quantity_min']) for r in eligible)],
                 'fit_role':'Refit on all 24 eligible cases after fixed held-out evaluation; experimental inference artifact.',
                 'target':order_metrics['target']},out/'order_leadtime_rf.joblib')
    write_csv('order_training_split.csv',[dict(r,split='train' if r in training else 'test' if r in testing else 'purged') for r in eligible])
    metrics={'trained_at_utc':datetime.now(timezone.utc).isoformat(),'model':'RandomForestRegressor',
             'parameters':{'n_estimators':200,'max_depth':6,'min_samples_leaf':2,'random_state':42},
             'stage_model':stage_metrics,'whole_production_order_model':order_metrics,
             'end_to_end_hybrid_accuracy':'Not measured: no matched factory resources/calendar/curing records.',
             'data_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'data').glob('*.csv')}}
    (out/'metrics.json').write_text(json.dumps(metrics,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(metrics,indent=2,ensure_ascii=False))


if __name__=='__main__': train()
