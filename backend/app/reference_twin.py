"""One SimPy realization for chairs and the conditional catalog extension.

Device and worker inputs are supplied by the reference profile.  A tunnel takes
one batch at a time; package-dry waiting happens outside that tunnel.  Space for
that waiting is an unbounded MODEL CONDITION, with its peak requirement reported
instead of being misrepresented as an observed inventory of drying racks.
"""
from collections import deque
from datetime import datetime
from math import isfinite

import simpy

from .factory_twin import HOUR, ZONE, ShiftClock, Workstation

ROUTE = ('cutting', 'assembly', 'puttying', 'sanding', 'painting', 'drying', 'packing')
ACTIVE = tuple(stage for stage in ROUTE if stage != 'drying')
MACHINE_STAGES = ('cutting', 'assembly', 'painting')


def _positive(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value <= 0:
        raise ValueError(f'Explicit positive {name} is required.')
    return float(value)


def _aware(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError('Reference simulation timestamps must include timezone.')
    return value.astimezone(ZONE)


def _peak(intervals):
    # Releases precede arrivals at an identical instant, so zero-time handovers
    # do not manufacture a requirement for one additional storage place.
    events = [(start, 1) for start, finish in intervals if finish > start]
    events += [(finish, -1) for start, finish in intervals if finish > start]
    occupancy = peak = 0
    for _, change in sorted(events):
        occupancy += change
        peak = max(peak, occupancy)
    return peak


def simulate_reference(jobs, as_of, config, *, trace=True, production_calendar=False):
    """Return ``(results_by_job_id, summary)`` without sampling or replications.

    ``jobs`` contain id, hours for the seven stages, optional ready timestamp,
    and cure_hours (minimum external holding time after tunnel exit). A completed
    drying operation is represented by hours['drying'] == 0.  For a documented
    already-active curing interval, cure_ready_at can reserve elapsed time once
    without pretending that the items occupy a hot tunnel throughout that wait.

    Jobs marked ambient bypass the chair tunnel and dry for their own specified
    elapsed time. Trace collection has no effect on event ordering or duration.

    Machine selection is first available with FIFO token rotation, an explicit
    dispatch rule of this reference model, not a claim about observed routing.
    """
    origin = _aware(as_of)
    jobs = list(jobs)
    if len({job['id'] for job in jobs}) != len(jobs):
        raise ValueError('Every reference simulation job must have a unique id.')
    for stage in ACTIVE:
        count = config.get('stations', {}).get(stage, {}).get('workers')
        if type(count) is not int or count < 1:
            raise ValueError('Explicit worker-position count required for ' + stage)
    groups = config.get('machine_groups', {})
    for stage in MACHINE_STAGES:
        devices = groups.get(stage)
        if not isinstance(devices, list) or not devices:
            raise ValueError('Explicit physical machine group required for ' + stage)
        if len({device.get('id') for device in devices}) != len(devices):
            raise ValueError('Machine identifiers must be distinct within ' + stage)
        for device in devices:
            if not device.get('id') or not device.get('name'):
                raise ValueError('Machine id and name must be supplied.')
            _positive(device.get('duration_factor'), 'device duration factor')
    # This published reference composes ONE technology unit.  It is a declared
    # configuration choice; supporting arbitrary expansion would need a staffing
    # and handling policy, rather than quietly multiplying the original workers.
    if config.get('drying_racks') != 1:
        raise ValueError('This reference requires its explicitly chosen single tunnel.')
    batch_capacity = config.get('units_per_rack')
    if type(batch_capacity) is not int or batch_capacity < 1:
        raise ValueError('Explicit tunnel batch capacity is required.')
    cycle_hours = _positive(config.get('drying_cycle_minutes'), 'tunnel minutes') / 60
    if cycle_hours > 8:
        raise ValueError('A complete reference tunnel cycle must fit the eight-hour shift.')
    package_hours = _positive(config.get('packing_min_hours'), 'package-dry hours')

    clock = ShiftClock(origin, production_calendar=production_calendar)
    env = simpy.Environment(initial_time=clock.start)
    stations = {
        stage: Workstation(stage, config['stations'][stage]['workers'], groups.get(stage))
        for stage in ACTIVE
    }
    cycle_ticks = round(cycle_hours * HOUR)
    waiting = deque()
    wake = env.event()
    results = {}
    batches = []
    curing_intervals = []
    holding_intervals = []

    def tunnel_dispatcher():
        nonlocal wake
        while True:
            if not waiting:
                wake = env.event()
                yield wake
            # Coalesce simultaneous arrivals, without waiting for a full load.
            yield env.timeout(0)
            start, closing = clock.window(env.now, "drying")
            if cycle_ticks > clock.longest_window:
                raise ValueError("A tunnel cycle must fit in a staffed work interval.")
            while start + cycle_ticks > closing:
                start, closing = clock.window(closing, "drying")
            if start > env.now:
                yield env.timeout(start - env.now)
            batch = [waiting.popleft() for _ in range(min(batch_capacity, len(waiting)))]
            yield env.timeout(cycle_ticks)
            record = None
            if trace:
                record = {
                    'batch_id': f'tunnel-batch-{len(batches)+1}',
                    'start': clock.timestamp(start).isoformat(),
                    'finish': clock.timestamp(env.now).isoformat(),
                    'size': len(batch), 'device_id': 'drying-tunnel-1',
                    'worker_id': 'drying-operator-position-1',
                }
                batches.append(record)
            for done in batch:
                done.succeed((record, done is batch[0]) if trace else None)

    def tunnel_event(arrival, record, records_work):
        # Charge one worker action per shared load.
        segments = []
        if records_work:
            segments.append({'start': record['start'], 'finish': record['finish'],
                             'hours': round(cycle_hours, 9), 'worker_id': record['worker_id']})
        return {
            'station': 'drying', 'phase': 'tunnel',
            'start': record['start'], 'finish': record['finish'],
            'hours': round(cycle_hours, 9),
            'waiting_hours': round((env.now - cycle_ticks - arrival) / HOUR, 9),
            'passive': False, 'device_id': record['device_id'],
            'device_label': 'FPRDI reference drying tunnel',
            'worker_id': record['worker_id'], 'batch_id': record['batch_id'],
            'batch_size': record['size'], 'work_segments': segments,
            'shared_batch_operation': True, 'records_batch_work': records_work,
        }

    def job_process(job):
        timeline = [] if trace else None
        ready = job.get('ready', origin)
        if ready != origin:
            wait = clock.tick(_aware(ready)) - env.now
            if wait > 0:
                yield env.timeout(wait)
        holding_started = None
        repairs = job.get('repair_hours', {})
        for stage in ROUTE:
            duration = job['hours'].get(stage, 0)
            if not isfinite(duration) or duration < 0:
                raise ValueError('Job hours must be finite and nonnegative.')
            if stage == 'drying':
                ambient = job.get('ambient', False)
                if duration > 0 and ambient:
                    hold_ticks = round(duration * HOUR)
                elif duration > 0:
                    arrival = env.now
                    done = env.event()
                    waiting.append(done)
                    if not wake.triggered:
                        wake.succeed()
                    result = yield done
                    if trace:
                        timeline.append(tunnel_event(arrival, *result))
                    configured = _positive(job.get('cure_hours', package_hours), 'job coating minimum hours')
                    hold_ticks = round(max(package_hours, configured) * HOUR)
                elif job.get('cure_ready_at'):
                    # The active hold already includes elapsed work and any prior tunnel cycle.
                    hold_ticks = max(0, clock.tick(_aware(job['cure_ready_at'])) - env.now)
                else:
                    continue
                holding_started = env.now
                yield env.timeout(hold_ticks)
                if trace and hold_ticks:
                    curing_intervals.append((holding_started, env.now))
                    timeline.append({
                        'station': 'drying', 'phase': 'ambient' if ambient else 'post_cure',
                        'start': clock.timestamp(holding_started).isoformat(),
                        'finish': clock.timestamp(env.now).isoformat(),
                        'hours': round(hold_ticks / HOUR, 9), 'waiting_hours': 0.0,
                        'passive': True, 'work_segments': [], 'device_id': None,
                        'device_label': 'Ambient drying area' if ambient else 'External package-dry holding area',
                        'holding_capacity_condition': 'Conditional on enough external space for the reported peak.',
                    })
                continue
            if duration == 0:
                continue
            arrival = env.now
            start, finish = stations[stage].reserve(
                arrival, duration, repairs.get(stage, 0), clock, timeline,
                job.get("equipment_factors", {}).get(stage),
            )
            if trace and stage == 'packing' and holding_started is not None:
                holding_intervals.append((holding_started, start))
                holding_started = None
            yield env.timeout(finish - arrival)
        if trace and holding_started is not None:
            holding_intervals.append((holding_started, env.now))
        results[job['id']] = {'finish': clock.timestamp(env.now), 'timeline': timeline or []}

    env.process(tunnel_dispatcher())
    for job in jobs:
        env.process(job_process(job))
    env.run()
    if len(results) != len(jobs):
        raise RuntimeError('Reference simulation failed to finish every job.')
    if not trace:
        return results, {}
    catalog = any(job.get('ambient', False) for job in jobs)
    peak_holding = _peak(holding_intervals)
    peak_curing = _peak(curing_intervals)
    summary = {
        'batch_count': len(batches),
        'largest_batch': max((b['size'] for b in batches), default=0),
        'drying_batches': batches,
        'required_peak_holding_units': peak_holding,
        'required_peak_curing_units': peak_curing,
        'holding_capacity_observed': None,
        'holding_is_capacity_requirement_not_inventory': True,
        'holding_capacity_condition': 'External space must accommodate the reported peak until packing begins. Actual capacity is unknown.',
        'dispatch_rule': 'First available physical device with FIFO token rotation.',
        'end_to_end_accuracy_verified': False,
    }
    if catalog:
        has_ambient = any(job.get('ambient') and (job['hours'].get('drying') or job.get('cure_ready_at'))
                          for job in jobs)
        if has_ambient and batches:
            summary['drying_mode'] = 'mixed_tunnel_and_ambient'
            summary['post_cure_elapsed_origin'] = 'Ambient drying starts after coating. Compatible chairs start their hold after tunnel exit.'
        elif has_ambient:
            summary['drying_mode'] = 'ambient'
            summary['post_cure_elapsed_origin'] = 'Ambient drying starts after coating.'
        elif batches:
            summary['drying_mode'] = 'batch_tunnel_then_external_package_dry_hold'
            summary['post_cure_elapsed_origin'] = 'Tunnel exit under the stated external ambient condition.'
        else:
            summary['drying_mode'] = 'remaining_hold' if curing_intervals else 'skipped'
    else:
        summary['drying_mode'] = 'batch_tunnel_then_external_package_dry_hold'
        summary['required_peak_holding_chairs'] = peak_holding
        summary['required_peak_curing_chairs'] = peak_curing
        summary['post_cure_elapsed_origin'] = 'Tunnel exit under the stated external ambient condition.'
    if batches or not catalog:
        summary['dispatch_rule'] += ' The tunnel dispatches available chairs without waiting to fill.'
        summary['operator_occupancy_condition'] = 'One dedicated tunnel operator covers each complete cycle within the eight-hour shift.'
        summary['loading_unloading_extra_minutes'] = None
        summary['loading_unloading_limitations'] = 'Separate handling times are unknown.'
    return results, summary
