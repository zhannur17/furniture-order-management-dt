"""No calendar promise is produced from undocumented production capacity."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from datetime import datetime, date
from types import SimpleNamespace

from app.factory_resources import (save_resources, load_resources,
    capacities, FactoryResourcesInput, ResourceRevisionConflict, CapacityDataMissing)
from app.estimation import build_estimate, factory_status
from app.factory_twin import simulate, ZONE
from app.schemas import OrderInput
from capacity_fixture import documented_test_resources


class DeadlineCapacityTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 17, 9, tzinfo=ZONE)
        # Validate requested dates against the same clock as the historical simulation.
        clock = self.enterContext(patch('app.schemas.datetime', wraps=datetime))
        clock.now.side_effect = lambda tz=None: self.now.astimezone(tz)
        self.temp = tempfile.TemporaryDirectory()
        self.config_path = Path(self.temp.name) / 'resources.json'
        self.env = patch.dict(os.environ, {'SYLVA_FACTORY_RESOURCES_FILE': str(self.config_path)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def order(self, quantity=1000, deadline='2027-02-03'):
        return OrderInput(customer={'name': 'capacity validation'}, requested_date=deadline,
            allow_backorder=True, items=[{'product_type': 'chair',
            'dimensions_mm': {'width': 450, 'height': 900, 'depth': 450}, 'material': 'solid_wood',
            'finish': 'painted', 'quantity': quantity, 'options': []}])

    def test_missing_inventory_has_no_invented_counts_or_saved_file(self):
        config = load_resources()
        self.assertEqual(config['status'], 'missing_verified_capacity')
        self.assertIsNone(config['drying_racks'])
        self.assertIsNone(config['units_per_rack'])
        self.assertIsNone(config['drying_capacity'])
        self.assertTrue(all(value is None for stage in config['stations'].values() for value in stage.values()))
        with self.assertRaises(CapacityDataMissing):
            capacities(config)
        self.assertFalse(self.config_path.exists())

    def test_1000_chairs_without_inventory_get_no_date_or_capacity_candidate(self):
        original = load_resources()
        with patch('app.estimation._schedule') as schedule:
            estimate, comparison = build_estimate(self.order(), [], self.now, compare=True)
        schedule.assert_not_called()
        self.assertEqual(estimate.assessment, 'insufficient_data')
        self.assertEqual(estimate.method, 'capacity_data_missing')
        self.assertTrue(all(value is None for value in (estimate.scheduled_completion, estimate.earliest,
                                                      estimate.most_likely, estimate.latest)))
        self.assertIsNone(estimate.deadline_plan['requested_date_feasible'])
        self.assertIsNone(estimate.deadline_plan['recommended_commitment'])
        self.assertIsNone(estimate.deadline_plan['candidate'])
        self.assertEqual(estimate.simulation.runs, 0)
        self.assertEqual(estimate.timeline, [])
        self.assertIsNone(comparison)
        self.assertEqual(load_resources(), original)
        self.assertTrue(estimate.model_info['capacity_data_missing'])
        self.assertFalse(estimate.model_info['calendar_forecast_computed'])

    def test_numbers_and_confirmation_without_inventory_reference_remain_unknown(self):
        legacy = documented_test_resources()
        legacy.pop('evidence_note')
        self.config_path.write_text(json.dumps(legacy), encoding='utf8')
        config = load_resources()
        self.assertTrue(config['unverified_legacy_configuration_discarded'])
        self.assertIsNone(config['drying_capacity'])
        self.assertIsNone(config['stations']['cutting']['machines'])
        estimate, _ = build_estimate(self.order(), [], self.now, resources=legacy)
        self.assertIsNone(estimate.most_likely)
        self.assertEqual(json.loads(self.config_path.read_text(encoding='utf8')), legacy)

    def test_explicit_test_inventory_enables_schedule_but_never_multiplies_resources(self):
        config = documented_test_resources()
        saved = save_resources(config)
        estimate, _ = build_estimate(self.order(), [], self.now)
        self.assertEqual(estimate.method, 'ml_simpy_hybrid')
        self.assertIsNotNone(estimate.most_likely)
        self.assertFalse(estimate.deadline_plan['requested_date_feasible'])
        self.assertEqual(estimate.deadline_plan['recommended_commitment'], estimate.p80.isoformat())
        self.assertIsNone(estimate.deadline_plan['candidate'])
        self.assertFalse(estimate.deadline_plan['capacity_search_enabled'])
        self.assertEqual(load_resources(), saved)
        self.assertFalse(estimate.model_info['end_to_end_accuracy_verified'])
        self.assertLess(estimate.simulation.duration_seconds, 10)

    def test_feasible_date_recommends_p80_even_when_request_is_later(self):
        save_resources(documented_test_resources())
        estimate, _ = build_estimate(self.order(quantity=1, deadline='2099-01-01'), [], self.now)
        self.assertTrue(estimate.deadline_plan['requested_date_feasible'])
        self.assertEqual(estimate.deadline_plan['recommended_commitment'], estimate.p80.isoformat())
        self.assertLess(estimate.p80, date(2099, 1, 1))
        self.assertIsNone(estimate.deadline_plan['candidate'])

    def test_early_requested_date_is_not_faked_even_with_documented_capacity(self):
        config = documented_test_resources(drying_racks=4, units_per_rack=10)
        estimate, _ = build_estimate(self.order(quantity=1, deadline='2026-12-18'), [], self.now, resources=config)
        self.assertFalse(estimate.deadline_plan['requested_date_feasible'])
        self.assertEqual(estimate.deadline_plan['recommended_commitment'], estimate.p80.isoformat())
        self.assertGreater(estimate.p80.isoformat(), '2026-12-18')
        self.assertIsNone(estimate.deadline_plan['candidate'])

    def test_workers_and_machines_are_distinct_capacity_constraints(self):
        jobs = [{'id': i, 'hours': {'cutting': 1}} for i in range(4)]
        one = simulate(jobs, self.now, route=('cutting',), capacities={'cutting': 4}, worker_capacities={'cutting': 1})
        four = simulate(jobs, self.now, route=('cutting',), capacities={'cutting': 4}, worker_capacities={'cutting': 4})
        self.assertEqual(max(value['finish'] for value in one.values()).hour, 13)
        self.assertEqual(max(value['finish'] for value in four.values()).hour, 10)

    def test_reference_confirmation_counts_and_revision_are_required_to_save(self):
        config = documented_test_resources()
        for change in ({'evidence_note': ''}, {'confirmed_by_manager': False}, {'units_per_rack': 0}):
            with self.assertRaises(ValueError):
                save_resources(config | change)
            self.assertFalse(self.config_path.exists())
        save_resources(config)
        with self.assertRaises(ResourceRevisionConflict):
            save_resources(config)
        invalid = copy.deepcopy(load_resources())
        invalid['stations']['painting']['workers'] = 21
        with self.assertRaises(ValueError):
            FactoryResourcesInput.model_validate(invalid)
        self.assertEqual(load_resources()['revision'], 1)

    def test_explicit_two_single_slots_are_a_stress_fixture_not_a_default(self):
        estimate, _ = build_estimate(self.order(quantity=1001), [], self.now, resources=documented_test_resources())
        self.assertGreaterEqual((estimate.scheduled_completion - self.now).days, 1001)
        self.assertEqual(estimate.model_info['station_capacities']['drying'], 2)

    def test_unknown_factory_capacity_is_not_shown_as_zero_or_free_hours(self):
        view = factory_status([], self.now)
        self.assertEqual(view.configuration_status, 'missing_verified_capacity')
        self.assertIsNone(view.bottleneck)
        for station in view.stations:
            self.assertIsNone(station.utilization)
            self.assertIsNone(station.work_ahead_hours)
            self.assertIsNone(station.free_capacity_hours)

    def test_missing_capacity_blocks_commitment_even_for_a_far_future_date(self):
        from app.main import validate_committed_date
        from app.errors import OrderError
        payload = self.order(quantity=1)
        order = SimpleNamespace(customer=payload.customer.model_dump(), requested_date=payload.requested_date,
            items=[item.model_dump() for item in payload.items], allow_backorder=True)
        with self.assertRaises(OrderError) as raised:
            validate_committed_date(order, [], self.now, date(2099, 1, 1))
        self.assertEqual(raised.exception.code, 'capacity_data_missing')

    def test_unverified_saved_date_is_suppressed_without_changing_commitment(self):
        from app.main import suppress_unverified_quote
        order = SimpleNamespace(estimate={'most_likely': '2029-09-24', 'model_info': {}},
            requested_date=date(2027, 2, 3), items=[item.model_dump() for item in self.order().items],
            comparison={'digital_twin': '2029-09-24'}, committed_date=date(2027, 2, 3))
        suppress_unverified_quote(order)
        self.assertIsNone(order.estimate['most_likely'])
        self.assertEqual(order.estimate['assessment'], 'insufficient_data')
        self.assertIsNone(order.comparison)
        self.assertEqual(order.committed_date, date(2027, 2, 3))


if __name__ == '__main__':
    unittest.main()
