"""DIP-21 / 28: matching release rules and capacity windows."""
import unittest
from datetime import datetime
from unittest.mock import patch

from pydantic import ValidationError

from app.estimation import build_estimate, factory_status
from app.factory_twin import ZONE
from app.reference_profile import reference_profile
from app.schemas import OrderInput
from test_catalog_workload import catalog_item


class MaterialAndLoad(unittest.TestCase):
    now = datetime(2026, 12, 23, 14, tzinfo=ZONE)

    def status(self, queue):
        with patch("app.estimation.load_resources", return_value=reference_profile()):
            return factory_status(queue, self.now)

    def test_latest_delivery_applies_to_whole_order_and_rolls_past_holidays(self):
        items = [catalog_item("chair", material_available_on="2027-01-01"),
                 catalog_item("kitchen", material_available_on="2026-12-28")]
        payload = OrderInput(customer={"name":"Test"}, requested_date="2099-01-01", items=items)
        result, _ = build_estimate(payload, [], self.now, resources=reference_profile())
        self.assertEqual(str(result.material_ready_date), "2027-01-01")
        for line in (0,1):
            first = min(r["start"] for r in result.timeline if r["item_index"]==line)
            self.assertGreaterEqual(first, "2027-01-05T09:50")
        self.assertEqual(result.simulation.runs, 200)

    def test_invalid_date_rejected_and_omitted_field_compatible(self):
        self.assertNotIn("material_available_on", catalog_item("chair").model_dump())
        for value in (False, 98765, "2026-02-29", "12/02/2027"):
            with self.assertRaises(ValidationError):
                catalog_item("chair", material_available_on=value)

    def test_partial_day_only_remaining_capacity(self):
        empty = self.status([])
        self.assertIsNone(empty.bottleneck)
        cutting = next(s for s in empty.stations if s.station=="cutting")
        self.assertAlmostEqual(cutting.free_capacity_hours, 2*(3+9*(480-50-50)/60), places=2)
        deferred = catalog_item("chair", material_available_on="2027-03-01").model_dump(mode="json")
        state = self.status([[deferred]])
        self.assertTrue(all(s.utilization==0 for s in state.stations))
        self.assertTrue(any(s.work_ahead_hours>0 for s in state.stations))

    def test_active_work_includes_no_passive_storage(self):
        queued = catalog_item("dining_table", quantity=7).model_dump()
        queued.update(_completed_stages=["cutting"])
        state = self.status([[queued]])
        by_stage = {s.station: s for s in state.stations}
        self.assertGreater(by_stage["assembly"].utilization, 0)
        self.assertEqual(by_stage["cutting"].queue_length, 0)
        self.assertEqual(by_stage["drying"].work_ahead_hours, 0)
        self.assertIsNotNone(state.bottleneck)
