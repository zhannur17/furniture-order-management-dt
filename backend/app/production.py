"""Persisted manager-reported order stages, kept distinct from forecast time.

The order-level event confirms that the stage has finished for all its items.
It is not machine telemetry and does not manufacture per-unit actual timestamps.
"""
from copy import deepcopy
from datetime import datetime, time, timedelta
from math import isfinite
import heapq
from zoneinfo import ZoneInfo

from .errors import OrderError
from .factory_resources import load_resources, is_documented, capacities, default_resources
from .reference_profile import is_reference_profile,profile_scope_issues

ZONE = ZoneInfo('Asia/Almaty')
ROUTE = ('cutting','assembly','puttying','sanding','painting','drying','packing')
TITLES = {'cutting':'Cutting','assembly':'Assembly','puttying':'Puttying',
          'sanding':'Sanding','painting':'Painting','drying':'Drying','packing':'Packing'}
COATING = {'painted':48.0,'veneer':24.0}
TRACKING_NOTE = 'The manager confirms the stage for the whole order; data do not come from machine telemetry.'


def _aware(value):
    if isinstance(value,str):
        value=datetime.fromisoformat(value)
    if value.tzinfo is None:
        raise ValueError('Production timestamps must include timezone')
    return value.astimezone(ZONE)


def _next_shift(now):
    now=_aware(now)
    if now.weekday()<5 and time(9)<=now.time().replace(tzinfo=None)<time(17):
        return now
    if now.weekday()<5 and now.time().replace(tzinfo=None)<time(9):
        return datetime.combine(now.date(),time(9),ZONE)
    day=now.date()+timedelta(days=1)
    while day.weekday()>=5:
        day+=timedelta(days=1)
    return datetime.combine(day,time(9),ZONE)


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
    values=[]
    for item in items:
        default=config['packing_min_hours'] if is_reference_profile(config) and item.get('finish')=='painted' else COATING.get(item.get('finish'),0.0)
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
        if is_reference_profile(config):
            hours = max(hours, config['packing_min_hours'])
        values.append(hours)
    return max(values,default=0.0)


def required_route(items):
    return ROUTE if any(item.get('finish') in COATING for item in items) else ('cutting','assembly','packing')


def drying_envelope(order):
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
        if profile_scope_issues(order.items or []):
            return {'drying_stage_min_elapsed_hours':None,'drying_stage_units':count,'drying_stage_capacity':None,
                    'drying_capacity_missing':True,'drying_stage_basis':'Unsupported product in the research chair tunnel',
                    'drying_stage_limitations':'Reference tunnel capacity is not established for this furniture.'}
        stored=getattr(order,'production',None) or {}
        actual=next((row.get('started_at') for row in stored.get('stages',[]) if row.get('stage')=='drying' and row.get('started_at')),None)
        start=_aware(actual) if actual else datetime.now(ZONE)
        cursor=start
        batches=(count+config['units_per_rack']-1)//config['units_per_rack']
        cycle=timedelta(minutes=config['drying_cycle_minutes'])
        for _ in range(batches):
            cursor=_next_shift(cursor)
            if cursor+cycle>datetime.combine(cursor.date(),time(17),ZONE):
                cursor=_next_shift(datetime.combine(cursor.date(),time(17),ZONE))
            cursor+=cycle
        hold=coating_minimum(order.items or [],config)
        elapsed=(cursor-start).total_seconds()/3600+hold
        return {'drying_stage_min_elapsed_hours':elapsed,'drying_stage_units':count,
                'drying_stage_capacity':config['units_per_rack'],'drying_capacity_missing':False,
                'drying_stage_basis':'Conditional reference: batch tunnel cycles in shift plus separate post-tunnel packing hold; all items assumed available at stage start',
                'drying_stage_limitations':'Composite research workshop; external holding capacity is unknown. These are manager reports, not telemetry.'}
    capacity=capacities(config)[0]['drying']
    rack_finish=[0.0]*capacity
    count=0
    for item in order.items or []:
        if item.get('finish') not in COATING:
            continue
        hours=coating_minimum([item])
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
    return {'drying_stage_min_elapsed_hours':max(coating_minimum(order.items or []),finite_capacity_min,planned_span),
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
    value.update(drying_envelope(order))
    stages=value['stages']
    # Re-render legacy saved labels without changing recorded execution times.
    for stage in stages:
        stage['title']=TITLES.get(stage['stage'],stage.get('title',stage['stage']))
    value['note']=TRACKING_NOTE
    active=next((stage for stage in stages if stage['status']=='active'),None)
    pending=next((stage for stage in stages if stage['status']=='pending'),None)
    current=active or pending
    eligible=order.status in ('confirmed','in_production') and not value.get('legacy_untracked',False)
    action=None;can_start=False;can_complete=False;reason=None
    if eligible and current:
        action={'action':'complete' if active else 'start','stage':current['stage'],'title':current['title']}
        if active:
            can_complete=True
            if current['stage']=='drying':
                value.update(drying_envelope(order))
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
            earliest=now
            material_ready=_material_ready(order)
            if current is stages[0] and material_ready and material_ready>earliest:
                earliest=material_ready
            if current['stage']!='drying':
                earliest=_next_shift(earliest)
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
                  'shift':'Mon-Fri 09:00-17:00 Asia/Almaty; passive drying 24/7',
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


def apply_action(order,action,stage,now):
    now=_aware(now)
    view=snapshot(order,now)
    if order.status not in ('confirmed','in_production'):
        raise OrderError(409,'invalid_transition','Stages can be changed only for a confirmed order in production.')
    current=view['next_action']
    if not current or current['stage']!=stage or current['action']!=action:
        raise OrderError(409,'invalid_stage_transition','Stages must follow route order. Complete the current stage first.')
    if action=='start' and not view['can_start']:
        raise OrderError(409,'stage_not_ready',view['blocked_reason'])
    if action=='complete' and not view['can_complete']:
        raise OrderError(409,'drying_not_finished',view['blocked_reason'])
    value=deepcopy(view)
    row=next(row for row in value['stages'] if row['stage']==stage)
    if action=='start':
        row.update(status='active',started_at=now.isoformat(),completed_at=None,not_before=None)
        if stage=='drying':
            value.update(drying_envelope(order))
            hold=value['drying_stage_min_elapsed_hours']
            row['not_before']=(now+timedelta(hours=hold)).isoformat() if hold is not None else None
        order.status='in_production'
    else:
        row.update(status='completed',completed_at=now.isoformat())
    value['updated_at']=now.isoformat()
    order.production=value
    if all(row['status']=='completed' for row in value['stages']):
        order.status='completed'
        order.completed_date=now.date()
    return refresh_snapshot(order,now)
