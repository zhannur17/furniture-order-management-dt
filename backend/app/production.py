"""Persisted manager-reported order stages, kept distinct from forecast time.

The order-level event confirms that the stage has finished for all its items.
Staff can explicitly report their workstations without inventing unit timestamps.
"""
from copy import deepcopy
from datetime import datetime, time, timedelta
from math import isfinite
import heapq
from zoneinfo import ZoneInfo

from .errors import OrderError
from .factory_resources import load_resources, is_documented, capacities, default_resources
from .factory_twin import ShiftClock, MINUTE
from .reference_profile import is_reference_profile,profile_scope_issues

ZONE = ZoneInfo('Asia/Almaty')
ROUTE = ('cutting','assembly','puttying','sanding','painting','drying','packing')
TITLES = {'cutting':'Cutting','assembly':'Assembly','puttying':'Puttying',
          'sanding':'Sanding','painting':'Painting','drying':'Drying','packing':'Packing'}
COATING = {'painted':48.0,'veneer':24.0}
TRACKING_NOTE = 'Staff report stages for whole orders. Only explicitly reported workstations are identified. No machine telemetry is collected.'


def _aware(value):
    if isinstance(value,str):
        value=datetime.fromisoformat(value)
    if value.tzinfo is None:
        raise ValueError('Production timestamps must include timezone')
    return value.astimezone(ZONE)


def _next_shift(now, stage='cutting', *, reference=True, cycle_minutes=0):
    """Match SimPy's shift, break, daily setup and indivisible tunnel windows."""
    clock = ShiftClock(_aware(now), production_calendar=reference)
    start, end = clock.window(clock.start, stage)
    cycle = round(cycle_minutes * MINUTE)
    if cycle > clock.longest_window:
        raise ValueError('A tunnel cycle must fit in a staffed work interval.')
    while start + cycle > end:
        start, end = clock.window(end, stage)
    return clock.timestamp(start)


def _workstations(config, stage):
    """Only named reference devices or explicit manual positions can be reported."""
    if not is_reference_profile(config) or stage == 'drying':
        return []
    machines = config['machine_groups'].get(stage)
    if machines:
        return [machine['id'] for machine in machines]
    return [f'{stage}-worker-position-{i+1}' for i in range(config['stations'][stage]['workers'])]


def _report_resources(row, resource_ids, now, config, other_reports):
    stage = row['stage']
    choices = _workstations(config, stage)
    selected = set(resource_ids)
    if not choices or len(selected) != len(resource_ids) or not selected.issubset(choices):
        raise OrderError(422, 'invalid_workstations', 'Choose distinct workstations for this stage and workshop.')
    occupied = [
        resource for report in other_reports if report
        for task in report.get('stages', [])
        if task.get('stage') == stage and task.get('status') == 'active'
        for resource in task.get('resource_ids', [])
        if resource in choices
    ]
    if selected.intersection(occupied):
        raise OrderError(409, 'workstation_busy', 'A selected workstation is already assigned to another order.')
    if selected and len(occupied) + len(selected) > config['stations'][stage]['workers']:
        raise OrderError(409, 'worker_limit', 'Reported assignments exceed the staffed positions at this stage.')
    if selected != set(row.get('resource_ids', [])):
        row['resource_ids'] = sorted(selected)
        row.setdefault('resource_history', []).append({'reported_at': now.isoformat(), 'resource_ids': sorted(selected)})


def _resources_for_order(order):
    saved=((getattr(order,'estimate',None) or {}).get('model_info') or {}).get('resource_configuration') or {}
    if is_reference_profile(saved):return saved
    current=load_resources()
    # A legacy order belongs to its own real/demo workshop, never automatically
    # to the newly activated research tunnel.
    return default_resources() if is_reference_profile(current) else current


def coating_minimum(items,config=None):
    """Largest explicitly configured coating floor; absent values use prototype defaults."""
    config=config if config is not None else load_resources()
    reference = is_reference_profile(config)
    values=[]
    for item in items:
        tunnel = reference and item.get('finish') == 'painted' and not profile_scope_issues([item])
        default = config['packing_min_hours'] if tunnel else COATING.get(item.get('finish'), 0.0)
        if not default:
            continue
        parameters=item.get('parameters') or {}
        raw=item.get('coating_min_drying_hours',parameters.get('coating_min_drying_hours',default))
        # An invalid stored legacy value never silently disables the protection.
        try:
            hours=float(raw)
            if not isfinite(hours) or hours<=0:
                raise ValueError('invalid coating floor')
        except (TypeError,ValueError):
            hours=default
        if tunnel:
            hours = max(hours, config['packing_min_hours'])
        values.append(hours)
    return max(values,default=0.0)


def required_route(items):
    return ROUTE if any(item.get('finish') in COATING for item in items) else ('cutting','assembly','packing')


def _ambient_hold(items, estimate, config):
    """At stage start every coated unit is ready. Ambient holds run concurrently."""
    if not items:
        return 0.0
    hold = coating_minimum(items, config)
    model = estimate.get("model_info") or {}
    minutes = (model.get("stage_predictions_minutes") or {}).get("drying")
    if isinstance(minutes, (int, float)) and isfinite(minutes):
        hold = max(hold, minutes / 60)
    for event in estimate.get("timeline") or []:
        if event.get("station") != "drying" or event.get("phase") != "ambient":
            continue
        hours = event.get("hours")
        if isinstance(hours, (int, float)) and isfinite(hours):
            hold = max(hold, hours)
        elif event.get("start") and event.get("finish"):
            try:
                duration = _aware(event["finish"]) - _aware(event["start"])
            except (TypeError, ValueError):
                continue
            hold = max(hold, duration.total_seconds() / 3600)
    return hold


def _reference_drying(order, config, count, now):
    estimate = order.estimate or {}
    catalog = (estimate.get("model_info") or {}).get("catalog_planning") is True
    if not catalog and profile_scope_issues(order.items or []):
        return {'drying_stage_min_elapsed_hours':None,'drying_stage_units':count,'drying_stage_capacity':None,
                'drying_capacity_missing':True,'drying_stage_basis':'Unsupported product in the research chair tunnel',
                'drying_stage_limitations':'Reference tunnel capacity is not established for this furniture.'}

    chairs, ambient = [], []
    for item in order.items or []:
        if item.get("finish") in COATING:
            group = ambient if profile_scope_issues([item]) else chairs
            group.append(item)

    stored = getattr(order, "production", None) or {}
    actual = next((row.get("started_at") for row in stored.get("stages", [])
                   if row.get("stage") == "drying" and row.get("started_at")), None)
    start = _aware(actual or now or datetime.now(ZONE))
    cursor = start
    chair_count = sum(int(item.get("quantity", 1)) for item in chairs)
    batch_size = config["units_per_rack"]
    cycle = timedelta(minutes=config["drying_cycle_minutes"])
    for _ in range(0, chair_count, batch_size):
        cursor = _next_shift(cursor, 'drying', cycle_minutes=config['drying_cycle_minutes'])
        cursor += cycle
    chair_hours = (cursor - start).total_seconds() / 3600 + coating_minimum(chairs, config)
    ambient_hours = _ambient_hold(ambient, estimate, config)
    steps = []
    if chairs:
        steps.append("Chair tunnel cycles run within staffed shifts, followed by the packing hold.")
    if ambient:
        steps.append("Ambient coating holds run continuously from the recorded stage start.")
    return {
        "drying_stage_min_elapsed_hours": max(chair_hours, ambient_hours),
        "drying_stage_units": count,
        "drying_stage_capacity": batch_size if chairs and not ambient else None,
        "drying_tunnel_units": chair_count,
        "drying_ambient_units": count - chair_count,
        "drying_capacity_missing": False,
        "drying_stage_basis": " ".join(steps) or "This finish skips drying.",
        "drying_stage_limitations": (
            "The model assumes all units are ready when the manager starts this stage "
            "and enough external holding space is available. Its capacity is unmeasured."
        ),
    }


def drying_envelope(order, now=None):
    """Conservative elapsed envelope for ALL coated units of this order.

    The manager reports the whole stage, not individual rack movements. Use the
    saved per-unit twin envelope where present and never less than the finite
    rack schedule of explicitly configured coating minima. This is an order
    stage bound, not fabricated per-unit execution history.
    """
    estimate=getattr(order,'estimate',None) or {}
    config=_resources_for_order(order)
    count=sum(max(0,int(item.get('quantity',1))) for item in order.items or [] if item.get('finish') in COATING)
    if not is_documented(config):
        return {'drying_stage_min_elapsed_hours':None,'drying_stage_units':count,
                'drying_stage_capacity':None,'drying_capacity_missing':True,
                'drying_stage_basis':'No documented drying capacity; elapsed whole-order envelope not calculated',
                'drying_stage_limitations':'Documented drying capacity is required; old illustrative counts are not used.'}
    if is_reference_profile(config):
        return _reference_drying(order, config, count, now)
    capacity=capacities(config)[0]['drying']
    rack_finish=[0.0]*capacity
    count=0
    for item in order.items or []:
        if item.get('finish') not in COATING:
            continue
        hours=coating_minimum([item], config)
        for _ in range(max(0,int(item.get('quantity',1)))):
            free_at=heapq.heappop(rack_finish)
            heapq.heappush(rack_finish,free_at+hours)
            count+=1
    finite_capacity_min=max(rack_finish,default=0.0)
    spans=[]
    saved_config=(estimate.get('model_info') or {}).get('resource_configuration') or {}
    same_inventory=is_documented(saved_config) and saved_config.get('stations')==config.get('stations') and saved_config.get('drying_racks')==config.get('drying_racks') and saved_config.get('units_per_rack')==config.get('units_per_rack') and saved_config.get('evidence_note')==config.get('evidence_note')
    for event in (estimate.get('timeline',[]) if same_inventory else []):
        if event.get('station',event.get('stage'))!='drying':
            continue
        try:
            start=_aware(event['start']);finish=_aware(event['finish'])
            if finish>=start:spans.append((start,finish))
        except (KeyError,TypeError,ValueError):
            continue
    planned_span=(max(b for a,b in spans)-min(a for a,b in spans)).total_seconds()/3600 if spans else 0.0
    return {'drying_stage_min_elapsed_hours':max(coating_minimum(order.items or [], config),finite_capacity_min,planned_span),
            'drying_stage_units':count,'drying_stage_capacity':capacity,'drying_capacity_missing':False,
            'drying_stage_basis':'Conservative whole-order envelope: maximum of saved planned per-unit drying span and finite-rack coating-minimum schedule; not observed rack telemetry',
            'drying_stage_limitations':'Manual tracking does not observe per-unit rack movements or actual cross-order rack occupancy; forecast still shares rack capacity across orders.'}


def fresh_production(order):
    return {'version':1,'tracking_source':'manual_manager_updates','tracking_level':'whole_order_stage',
            'stages':[{'stage':key,'title':TITLES[key],'status':'pending',
                       'started_at':None,'completed_at':None,'not_before':None}
                      for key in required_route(order.items or [])],
            'coating_min_drying_hours':coating_minimum(order.items or [],_resources_for_order(order)),**drying_envelope(order),
            'updated_at':None,'legacy_untracked':order.status=='completed',
            'note':TRACKING_NOTE}


def ensure_production(order):
    """Create an empty tracking document without inventing execution history."""
    value=getattr(order,'production',None)
    if not value:
        value=fresh_production(order)
        order.production=value
    return deepcopy(value)


def remaining_stages(production):
    """Internal backlog helper; active work is conservatively still outstanding."""
    if not production:
        return None
    return [stage['stage'] for stage in production.get('stages',[]) if stage.get('status')!='completed']


def _material_ready(order):
    value=(getattr(order,'estimate',None) or {}).get('material_ready_date')
    if not value:
        return None
    try:
        return datetime.combine(datetime.fromisoformat(value).date(),time(9),ZONE)
    except (TypeError,ValueError):
        return None


def snapshot(order,now):
    now=_aware(now)
    value=ensure_production(order)
    config=_resources_for_order(order)
    reference=is_reference_profile(config)
    value.update(drying_envelope(order, now))
    stages=value['stages']
    # Re-render legacy saved labels without changing recorded execution times.
    for stage in stages:
        stage['title']=TITLES.get(stage['stage'],stage.get('title',stage['stage']))
        stage.pop('paused_until', None)
    value['note']=TRACKING_NOTE
    active=next((stage for stage in stages if stage['status']=='active'),None)
    pending=next((stage for stage in stages if stage['status']=='pending'),None)
    current=active or pending
    eligible=order.status in ('confirmed','in_production') and not value.get('legacy_untracked',False)
    action=None;can_start=False;can_complete=False;reason=None
    if eligible and current:
        action={'action':'complete' if active else 'start','stage':current['stage'],'title':current['title']}
        action['workstations'] = _workstations(config, current['stage'])
        if action['workstations']:
            action['worker_limit'] = config['stations'][current['stage']]['workers']
        if active:
            can_complete=True
            if current['stage']=='drying':
                hold=value['drying_stage_min_elapsed_hours']
                if hold is None:
                    current['not_before']=None
                    can_complete=False
                    reason='Drying capacity is unknown. Supply actual data and their source; old illustrative 2/8-zone counts are not used to validate the whole order.'
                else:
                    deadline=_aware(current['started_at'])+timedelta(hours=hold)
                    current['not_before']=deadline.isoformat()
                    if now<deadline:
                        can_complete=False
                        reason='The minimum drying time for all items, considering capacity, has not elapsed. The stage can be completed no earlier than '+deadline.strftime('%d.%m.%Y %H:%M')+' (Almaty).'
            else:
                resume = _next_shift(now, current['stage'], reference=reference)
                if resume > now:
                    current['paused_until'] = resume.isoformat()
                    # At the exact end of a work segment a completion is valid.
                    last_tick = now - timedelta(microseconds=1)
                    if _next_shift(last_tick, current['stage'], reference=reference) != last_tick:
                        can_complete = False
                        reason = 'The staffed stage resumes at '+resume.strftime('%d.%m.%Y %H:%M')+' (Almaty).'
                if now <= _aware(current['started_at']):
                    can_complete = False
                    reason = 'Stage completion must follow its recorded start.'
        else:
            earliest=now
            material_ready=_material_ready(order)
            if current is stages[0] and material_ready and material_ready>earliest:
                earliest=material_ready
            if current['stage']!='drying':
                earliest=_next_shift(earliest, current['stage'], reference=reference)
            elif value.get('drying_tunnel_units'):
                earliest = _next_shift(earliest, 'drying', cycle_minutes=config['drying_cycle_minutes'])
            current['not_before']=earliest.isoformat()
            can_start=now>=earliest
            if not can_start:
                reason='Work can start no earlier than '+earliest.strftime('%d.%m.%Y %H:%M')+' (Almaty): materials or working shift.'
    elif value.get('legacy_untracked'):
        reason='The order was completed before stage tracking was enabled. Actual stage times were not reconstructed.'
    elif order.status in ('draft','estimated'):
        reason='Confirm the order first. The current view is a plan, not actual execution.'
    completed=sum(stage['status']=='completed' for stage in stages)
    value.update({'order_status':order.status,'current_stage':current['stage'] if current and order.status!='completed' else None,
                  'can_start':can_start,'can_complete':can_complete,'next_action':action,'blocked_reason':reason,
                  'completed_stage_count':completed,'total_stage_count':len(stages),
                  'percent_complete':round(100*completed/len(stages)) if stages else 0,
                  'shift':('Mon–Fri 09:00–17:00 Almaty, excluding listed holidays, daily setup and the 13:00–13:50 break. '
                           'Tunnel cycles require staff. Passive drying continues 24/7.' if reference else
                           'Mon–Fri 09:00–17:00 Almaty. Passive drying continues 24/7.'),
                  'as_of':now.isoformat()})
    return value


def refresh_snapshot(order,now):
    """Attach current derived fields to ORM response; caller persists in its transaction."""
    order.production=snapshot(order,now)
    return order.production


def mark_in_production(order,now):
    """Reserve the order for execution, without starting a fictional physical operation."""
    if order.status not in ('confirmed','in_production'):
        raise OrderError(409,'invalid_transition','Only a confirmed order can enter production.')
    ensure_production(order)
    order.status='in_production'
    return refresh_snapshot(order,now)


def require_all_completed(order):
    value=ensure_production(order)
    if value.get('legacy_untracked') or not value['stages'] or any(stage['status']!='completed' for stage in value['stages']):
        raise OrderError(409,'production_incomplete','The order cannot be completed until all stages, including drying and packing, are confirmed.')


def apply_action(order,action,stage,now,*,resource_ids=None,other_reports=()):
    now=_aware(now)
    view=snapshot(order,now)
    if order.status not in ('confirmed','in_production'):
        raise OrderError(409,'invalid_transition','Stages can be changed only for a confirmed order in production.')
    current=view['next_action']
    reassign = action == 'assign' and current and current['action'] == 'complete'
    if not current or current['stage']!=stage or (current['action']!=action and not reassign):
        raise OrderError(409,'invalid_stage_transition','Stages must follow route order. Complete the current stage first.')
    if action=='start' and not view['can_start']:
        raise OrderError(409,'stage_not_ready',view['blocked_reason'])
    if action=='complete' and not view['can_complete']:
        raise OrderError(409,'drying_not_finished' if stage=='drying' else 'stage_not_ready',view['blocked_reason'])
    if (action == 'complete' and resource_ids is not None) or (action == 'assign' and resource_ids is None):
        raise OrderError(422,'invalid_workstations','Report workstations at start or use the assign action.')
    value=deepcopy(view)
    row=next(row for row in value['stages'] if row['stage']==stage)
    if resource_ids is not None:
        if reassign and resource_ids and row.get('paused_until'):
            raise OrderError(409, 'stage_not_ready', 'Assign workstations during staffed hours.')
        _report_resources(row, resource_ids, now, _resources_for_order(order), other_reports)
    if action=='start':
        row.update(status='active',started_at=now.isoformat(),completed_at=None,not_before=None)
        if stage=='drying':
            hold=value['drying_stage_min_elapsed_hours']
            row['not_before']=(now+timedelta(hours=hold)).isoformat() if hold is not None else None
        order.status='in_production'
    elif action=='complete':
        row.update(status='completed',completed_at=now.isoformat())
    value['updated_at']=now.isoformat()
    order.production=value
    if all(row['status']=='completed' for row in value['stages']):
        order.status='completed'
        order.completed_date=now.date()
    return refresh_snapshot(order,now)
