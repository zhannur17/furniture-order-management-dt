"""Semantic checks for the published-reference batch and package-dry model.

Job service hours below are explicit isolated test inputs, not training records.
The resource profile keeps its separately documented source facts and choices.
"""
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timedelta, time
from time import perf_counter
import unittest

from app.factory_twin import ZONE
from app.reference_profile import reference_profile
from app.reference_twin import simulate_reference


def job(identifier, **hours):
    return {'id': identifier, 'hours': hours, 'cure_hours': 24}


class ReferenceTwinTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026, 12, 17, 9, tzinfo=ZONE)
        self.config = reference_profile()

    def test_fifty_one_ready_chairs_share_two_nonoverlapping_cycles(self):
        results, summary = simulate_reference([job(i, drying=1) for i in range(51)], self.start, self.config)
        self.assertEqual(summary['batch_count'], 2)
        self.assertEqual([batch['size'] for batch in summary['drying_batches']], [50, 1])
        first, second = summary['drying_batches']
        self.assertEqual(first['finish'], second['start'])
        self.assertEqual(datetime.fromisoformat(first['finish'])-datetime.fromisoformat(first['start']), timedelta(minutes=25))
        self.assertEqual(summary['required_peak_curing_chairs'], 51)
        self.assertEqual(summary['required_peak_holding_chairs'], 51)
        self.assertIsNone(summary['holding_capacity_observed'])
        self.assertTrue(summary['holding_is_capacity_requirement_not_inventory'])
        events = [event for result in results.values() for event in result['timeline'] if event.get('phase') == 'tunnel']
        self.assertEqual(len(events), 51)
        self.assertEqual(sum(event['records_batch_work'] for event in events), 2)
        self.assertAlmostEqual(sum(segment['hours'] for event in events for segment in event['work_segments']), 50/60, places=8)

    def test_one_available_chair_does_not_wait_for_a_full_batch(self):
        results, summary = simulate_reference([job('one', drying=1)], self.start, self.config)
        self.assertEqual(summary['largest_batch'], 1)
        tunnel = results['one']['timeline'][0]
        self.assertEqual(tunnel['start'], self.start.isoformat())
        self.assertEqual(tunnel['waiting_hours'], 0)

    def test_packaging_waits_for_explicit_coating_floor_outside_oven(self):
        item = job('coated', painting=.1, drying=48, packing=.1)
        item['cure_hours'] = 48
        results, _ = simulate_reference([item], self.start, self.config)
        events = results['coated']['timeline']
        painting = next(event for event in events if event['station'] == 'painting')
        tunnel = next(event for event in events if event.get('phase') == 'tunnel')
        hold = next(event for event in events if event.get('phase') == 'post_cure')
        packing = next(event for event in events if event['station'] == 'packing')
        self.assertEqual(datetime.fromisoformat(tunnel['finish'])-datetime.fromisoformat(tunnel['start']), timedelta(minutes=25))
        self.assertGreaterEqual(datetime.fromisoformat(packing['start']), datetime.fromisoformat(tunnel['finish'])+timedelta(hours=48))
        self.assertEqual(hold['start'], tunnel['finish'])
        self.assertEqual(hold['work_segments'], [])
        self.assertIsNone(hold['device_id'])

    def test_batch_cycle_must_fit_wholly_inside_worker_shift(self):
        friday = datetime(2026, 12, 18, 16, 50, tzinfo=ZONE)
        result, _ = simulate_reference([job(0, drying=1)], friday, self.config)
        event = result[0]['timeline'][0]
        self.assertEqual(datetime.fromisoformat(event['start']), datetime(2026, 12, 21, 9, tzinfo=ZONE))
        self.assertEqual(datetime.fromisoformat(event['finish']), datetime(2026, 12, 21, 9, 25, tzinfo=ZONE))

    def test_named_devices_workers_and_shift_segments_never_overlap(self):
        friday = datetime(2026, 12, 18, 16, tzinfo=ZONE)
        results, summary = simulate_reference([job(i, cutting=10, assembly=.5, puttying=.5,
            sanding=.5, painting=.5, drying=1, packing=.25) for i in range(8)], friday, self.config)
        daily = defaultdict(float)
        occupied = defaultdict(list)
        devices = defaultdict(list)
        used_devices = set()
        for result in results.values():
            for event in result['timeline']:
                if event.get('device_id') and not event.get('shared_batch_operation'):
                    devices[event['device_id']].append((event['start'], event['finish']))
                    used_devices.add(event['device_id'])
                for segment in event['work_segments']:
                    start, finish = (datetime.fromisoformat(segment[key]) for key in ('start', 'finish'))
                    self.assertEqual(start.date(), finish.date())
                    self.assertLess(start.weekday(), 5)
                    self.assertGreaterEqual(start.time(), time(9))
                    self.assertLessEqual(finish.time(), time(17))
                    daily[segment['worker_id'], start.date()] += segment['hours']
                    occupied[segment['worker_id']].append((segment['start'], segment['finish']))
        for resource in list(occupied.values()) + list(devices.values()):
            resource.sort()
            self.assertTrue(all(a[1] <= b[0] for a, b in zip(resource, resource[1:])))
        self.assertTrue(all(hours <= 8+1e-7 for hours in daily.values()))
        self.assertGreater(len(used_devices & {'band_saw', 'table_saw', 'miter_saw', 'planer'}), 1)
        self.assertLessEqual(summary['largest_batch'], 50)

    def test_different_orders_share_tunnel_and_resources(self):
        items = [job(('order-a', i), drying=1) for i in range(30)]
        items += [job(('order-b', i), drying=1) for i in range(30)]
        results, summary = simulate_reference(items, self.start, self.config)
        self.assertEqual(summary['batch_count'], 2)
        first_batch = summary['drying_batches'][0]['batch_id']
        participants = {identifier[0] for identifier, value in results.items()
                        if any(event.get('batch_id') == first_batch for event in value['timeline'])}
        self.assertEqual(participants, {'order-a', 'order-b'})

    def test_service_model_predictions_control_date_and_more_units_do_not_finish_earlier(self):
        quick, _ = simulate_reference([job(i, cutting=.5, assembly=.2, packing=.1) for i in range(2)], self.start, self.config)
        slower, _ = simulate_reference([job(i, cutting=10, assembly=.2, packing=.1) for i in range(2)], self.start, self.config)
        larger, _ = simulate_reference([job(i, cutting=.5, assembly=.2, packing=.1) for i in range(20)], self.start, self.config)
        self.assertGreater(max(v['finish'] for v in slower.values()), max(v['finish'] for v in quick.values()))
        self.assertGreaterEqual(max(v['finish'] for v in larger.values()), max(v['finish'] for v in quick.values()))

    def test_already_running_cure_does_not_seize_another_oven_cycle(self):
        deadline = self.start+timedelta(hours=30)
        item = job('active-cure', drying=0, packing=.1)
        item['cure_ready_at'] = deadline
        result, summary = simulate_reference([item], self.start, self.config)
        self.assertEqual(summary['batch_count'], 0)
        self.assertFalse(any(event.get('phase') == 'tunnel' for event in result['active-cure']['timeline']))
        packing = next(event for event in result['active-cure']['timeline'] if event['station'] == 'packing')
        self.assertGreaterEqual(datetime.fromisoformat(packing['start']), deadline)

    def test_missing_source_counts_are_not_replaced_by_one_machine(self):
        for field in ('units_per_rack', 'drying_cycle_minutes', 'packing_min_hours'):
            invalid = deepcopy(self.config)
            invalid[field] = None
            with self.assertRaises(ValueError):
                simulate_reference([job(0, drying=1)], self.start, invalid)
        invalid = deepcopy(self.config)
        invalid['stations']['puttying']['workers'] = None
        with self.assertRaises(ValueError):
            simulate_reference([job(0, puttying=1)], self.start, invalid)

    def test_over_one_thousand_jobs_finish_with_finite_shared_batches(self):
        started = perf_counter()
        results, summary = simulate_reference([job(i, cutting=.2, assembly=.1, painting=.05,
            drying=1, packing=.05) for i in range(1001)], self.start, self.config)
        self.assertEqual(len(results), 1001)
        self.assertLessEqual(summary['largest_batch'], 50)
        self.assertGreater(summary['batch_count'], 1)
        self.assertGreater(summary['required_peak_holding_chairs'], 0)
        self.assertLess(perf_counter()-started, 10)


if __name__ == '__main__':
    unittest.main()
