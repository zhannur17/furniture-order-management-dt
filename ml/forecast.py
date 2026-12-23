"""Experimental ML + deterministic SimPy forecast of multi-item orders."""
import argparse
import json
import math
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import joblib
import simpy

from train import order_features

ROOT=Path(__file__).resolve().parent
ZONE=ZoneInfo('Asia/Almaty')
ROUTE=('cutting','assembly','puttying','sanding','painting','drying','packing')


def shift_start(value):
    while value.weekday()>=5 or value.time()>=time(17):
        value=datetime.combine(value.date()+timedelta(days=1),time(9),value.tzinfo)
    if value.time()<time(9): value=datetime.combine(value.date(),time(9),value.tzinfo)
    return value


def predict(request):
    as_of=datetime.fromisoformat(request['as_of'])
    if as_of.tzinfo is None: raise ValueError('as_of must include a UTC offset')
    as_of=as_of.astimezone(ZONE)
    scenario=request.get('scenario','before')
    if scenario not in ('before','after'): raise ValueError('scenario must be before or after')
    items=request['items']
    if not items: raise ValueError('At least one item is required')
    repeats=request.get('order_repetitions',1)
    if type(repeats) is not int or not 1<=repeats<=5000:
        raise ValueError('order_repetitions must be an integer from 1 to 5000')
    stages=joblib.load(ROOT/'models'/'stage_duration_rf.joblib')
    orders=joblib.load(ROOT/'models'/'order_leadtime_rf.joblib')
    durations={op:round(float(stages['model'].predict([{'operation':op,'scenario':scenario}])[0]),6)/60 for op in ROUTE}
    floors=request.get('coating_min_drying_hours',{})
    if not isinstance(floors,dict): raise ValueError('coating_min_drying_hours must be an object')
    if any(not math.isfinite(float(v)) or float(v)<0 for v in floors.values()): raise ValueError('Drying floors must be finite and nonnegative')
    capacities=request.get('station_capacities',{})
    if set(capacities)-set(ROUTE): raise ValueError('Unknown station capacity')
    if any(type(v) is not int or v<1 for v in capacities.values()): raise ValueError('Station capacities must be positive integers')
    env=simpy.Environment()
    machines={op:simpy.Resource(env,capacity=capacities.get(op,1)) for op in ROUTE}
    workers={op:simpy.Resource(env,capacity=capacities.get(op,1)) for op in ROUTE if op!='drying'}
    timeline=[];unit_finishes={};ml=[];jobs=[]
    ids=set()
    for item in items:
        item_id=item['id']
        if item_id in ids: raise ValueError('Item IDs must be unique')
        ids.add(item_id)
        units=item['units']
        if type(units) is not int or not 1<=units<=100: raise ValueError('units must be an integer from 1 to 100')
        finish=item.get('finish','painted')
        if finish!='painted': raise ValueError('Whole-order training coverage is limited to painted routes')
        if finish not in floors or float(floors[finish])<=0:
            raise ValueError('Specify a positive coating_min_drying_hours for the painted finish; no verified universal curing time is available')
        # No silent conversion of source Quantity into the UI unit count.
        source_qty=float(item['quantity_source_units'])
        low,high=orders['quantity_source_range']
        name=item['source_item'].strip().lower()
        if name not in orders['supported_items']: raise ValueError('No real-order model coverage for source_item: '+name)
        if not math.isfinite(source_qty) or not low<=source_qty<=high: raise ValueError('quantity_source_units outside observed range')
        started=datetime.fromisoformat(item.get('started_at',as_of.isoformat()))
        if started.tzinfo is None or started>as_of: raise ValueError('started_at must be timezone-aware and no later than as_of')
        completed=item.get('completed_stages',[])
        if completed!=list(ROUTE[:len(completed)]): raise ValueError('completed_stages must be a completed route prefix')
        if completed and 'started_at' not in item: raise ValueError('started_at required with completed_stages')
        total_days=float(orders['model'].predict([order_features(name,source_qty,started)])[0])
        ml.append({'item_id':item_id,'predicted_total_calendar_days':total_days,
                   'completion':max(as_of,started+timedelta(days=total_days)).isoformat(),
                   'coverage':'experimental observed machining-to-packing target',
                   'finish_not_a_learned_feature':True})
        for repeat in range(repeats):
            job_id=item_id if repeats==1 else f'ORDER-{repeat+1:04d}/{item_id}'
            for unit in range(units): jobs.append((job_id,unit,finish,completed))
    if len(jobs)>5000: raise ValueError('Local preview supports at most 5000 total physical units per calculation')
    # Interleave positions by order, so order 1 is released before order 2.
    if repeats>1: jobs.sort(key=lambda j:int(j[0].split('/')[0].split('-')[1]))
    def now(): return as_of+timedelta(hours=env.now)
    def wait_until(value): return max(0,(value-as_of).total_seconds()/3600-env.now)
    def work(duration,segments):
        remaining=duration
        while remaining>1e-8:
            yield env.timeout(wait_until(shift_start(now())))
            close=datetime.combine(now().date(),time(17),ZONE)
            used=min(remaining,(close-now()).total_seconds()/3600)
            start=now();yield env.timeout(used)
            segments.append({'start':start.isoformat(),'finish':now().isoformat(),'hours':used})
            remaining-=used
    def process(item_id,unit,finish,completed):
        for op in ROUTE:
            if op in completed or (finish=='raw' and op in ('painting','drying')): continue
            duration=durations[op]
            if op=='drying': duration=max(duration,float(floors.get(finish,0)))
            segments=[]
            with machines[op].request() as machine:
                if op=='drying':
                    yield machine;start=now();yield env.timeout(duration)
                else:
                    with workers[op].request() as worker:
                        yield machine & worker
                        yield env.timeout(wait_until(shift_start(now())))
                        start=now();yield env.process(work(duration,segments))
            timeline.append({'item_id':item_id,'unit':unit+1,'stage':op,'start':start.isoformat(),
                             'finish':now().isoformat(),'hours':duration,'passive':op=='drying','work_segments':segments,
                             'duration_source':'ML stage model + configured coating minimum' if op=='drying' else 'ML stage model'})
        unit_finishes[(item_id,unit)]=now()
    for job in jobs: env.process(process(*job))
    env.run()
    physical=max(unit_finishes.values())
    ml_finish=max(datetime.fromisoformat(m['completion']) for m in ml)
    order_finishes={}
    for (item_id,unit),finish_at in unit_finishes.items():
        order_key='ORDER-0001' if repeats==1 else item_id.split('/')[0]
        order_finishes[order_key]=max(order_finishes.get(order_key,as_of),finish_at)
    sorted_finishes=sorted(order_finishes.values())
    return {'method':'ml_stage_simpy_hybrid','forecast_completion':physical.isoformat(),
            'simpy_completion':physical.isoformat(),'ml_order_completion':ml_finish.isoformat(),
            'aggregation_rule':'Trained stage-duration Random Forest -> finite-resource SimPy schedule -> completion of last item. Historical total-leadtime RF is diagnostic only.',
            'historical_total_leadtime_model_used_for_completion':False,
            'order_ml':ml,'stage_predictions_minutes':{k:v*60 for k,v in durations.items()},'timeline':timeline,
            'batch':{'order_count':repeats,'total_units':len(jobs),'release_policy':'All identical orders available at as_of; FIFO by order; shared finite resources',
                     'first_order_completion':sorted_finishes[0].isoformat(),'last_order_completion':sorted_finishes[-1].isoformat(),
                     'calendar_days_until_last':(physical-as_of).total_seconds()/86400,
                     'order_completions':{k:v.isoformat() for k,v in order_finishes.items()},
                     'ml_load_coverage':'Not trained on factory backlog or order repetitions; ML date is for individual source items only',
                     'scenario_not_training_data':True},
            'simulation':{'engine':'SimPy','runs':1,'shift':'Mon-Fri 09:00-17:00 Asia/Almaty','workers':'Dedicated worker per active station slot','drying':'Passive 24/7 with finite rack capacity'},
            'assumptions':{'coating_min_drying_hours':floors,'station_capacities':{op:capacities.get(op,1) for op in ROUTE},
                           'cross_factory_combination':True,'stage_lead_times_used_as_service_time_proxy':True,
                           'active_operation_preemption':'Pause at shift end; machine reserved until continuation.',
                           'work_in_progress':'Only route prefix completed; in-progress partial work and external backlog not represented.'},
            'validation_status':'Experimental. End-to-end accuracy unmeasured; actual drying completion not present in order training labels.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--input',required=True);parser.add_argument('--output')
    args=parser.parse_args();result=predict(json.loads(Path(args.input).read_text(encoding='utf-8')))
    text=json.dumps(result,ensure_ascii=False,indent=2)
    if args.output: Path(args.output).write_text(text,encoding='utf-8')
    else: print(text)
