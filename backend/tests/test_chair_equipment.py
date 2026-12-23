"""Reproduce the chair workload and test the effect of dispatch and staffing."""
from collections import Counter
from copy import deepcopy
from datetime import datetime
import unittest

from app.estimation import build_estimate, _jobs
from app.forecast_runs import ForecastTrials
from app.ml_duration import equipment_durations, cycle_durations
from app.work_calendar import holiday_dates
from app.factory_twin import DAILY_SETUP
from app.reference_profile import reference_profile
from app.reference_twin import simulate_reference
from app.schemas import OrderInput
from app.technology import construction
from test_catalog_workload import catalog_item, tables


def chair(quantity=1, **overrides):
    return catalog_item("chair", material="solid_wood", quantity=quantity, **{
        "dimensions_mm": {"width": 450, "height": 650, "depth": 700},
        "product_parameters": {"armrests": True, "back_style": "solid"},
        "coating_min_drying_hours": 24, **overrides,
    }).model_dump()


class ChairEquipmentTest(unittest.TestCase):
    start = datetime.fromisoformat("2026-12-23T15:54:17.118421+05:00")

    def test_no_size_discount_or_double_speed_scaling(self):
        config = reference_profile()
        minutes, _ = cycle_durations()
        sample = chair(12)
        means, factors, info = equipment_durations()
        self.assertEqual(len(info["device_minutes"]), 9)
        self.assertEqual(info["fitted_observations"], 342)
        self.assertFalse(info["end_to_end_accuracy_verified"])
        profile = construction(sample)
        for stage in ("cutting", "painting"):
            self.assertAlmostEqual(profile["workload_factors"][stage], 1.0)
        jobs = _jobs([sample, tables().model_dump()], [], self.start, minutes, 0, config)
        self.assertNotIn("equipment_factors", jobs[-1])
        original = _jobs([sample], [], self.start, minutes, 0, config, study=True)
        self.assertNotIn("equipment_factors", original[0])
        self.assertAlmostEqual(original[0]["hours"]["painting"] * 60, minutes["painting"] / 4)
        results, _ = simulate_reference(jobs, self.start, config)
        seen = set()
        for (_, index, _), result in results.items():
            for row in result["timeline"]:
                stage = row["station"]
                if stage not in means or index != 0:
                    self.assertFalse(row.get("equipment_model_used"))
                    continue
                device = row["device_id"]
                seen.add(device)
                self.assertTrue(row["equipment_model_used"])
                expected = (minutes[stage] * info["device_minutes"][device] / means[stage]
                            * profile["workload_factors"][stage])
                self.assertAlmostEqual(row["hours"] * 60, expected, places=5)
                self.assertAlmostEqual(row["duration_factor"], factors[stage][device])
        self.assertEqual(seen, set(info["device_minutes"]))

    def test_full_order_and_cutter_sensitivity(self):
        config = reference_profile()
        active = [[dict(chair(4, coating_min_drying_hours=48),
                        _completed_stages=["cutting", "assembly", "puttying"])],
                  [chair(2, finish="raw", coating_min_drying_hours=0)]]
        items = [chair(100, dimensions_mm={"width": 500, "height": 800, "depth": 350})]
        order = OrderInput(customer={"name": "Replay"}, requested_date="2099-01-01", items=items)
        estimate, _ = build_estimate(order, active, self.start, resources=config)
        self.assertEqual(estimate.model_info["equipment_model"]["item_indices"], [0])
        self.assertEqual(estimate.simulation.runs, 200)
        counts = Counter(t.get("phase", t["station"]) for t in estimate.timeline)
        for stage in ("cutting", "assembly", "puttying", "sanding", "painting", "tunnel", "post_cure", "packing"):
            self.assertEqual(counts[stage], 100)
        self.assertTrue(all(t["hours"] >= 24 for t in estimate.timeline if t.get("phase") == "post_cure"))
        self.assertEqual(estimate.scheduled_completion.isoformat(),
                         max(t["finish"] for t in estimate.timeline if t["station"] == "packing"))
        self.assertEqual(estimate.model_info["forecast_version"], "chair-cycle-v4")
        self.assertEqual(estimate.model_info["fitted_observations"], 231)
        self.assertEqual(estimate.p80.isoformat(), "2027-01-13")
        self.assertGreater(sum(t["hours"] for t in estimate.timeline if t["station"] == "cutting"), 120)
        for event in estimate.timeline:
            for seg in event["work_segments"]:
                start, end = (datetime.fromisoformat(seg[k]) for k in ("start", "finish"))
                self.assertNotIn(start.date(), holiday_dates())
                self.assertLess(start.weekday(), 5)
                self.assertEqual(end.date(), start.date())
                self.assertGreaterEqual(start.hour * 60 + start.minute, 540 + DAILY_SETUP[event["station"]])
                self.assertLessEqual(end, start.replace(hour=17, minute=0, second=0, microsecond=0))
                self.assertTrue(end <= start.replace(hour=13, minute=0, second=0, microsecond=0)
                                or start >= start.replace(hour=13, minute=50, second=0, microsecond=0))
        # Change only the number of cutters in a separate trial set.
        # Keep reference routing, device groups and seeds identical.
        minutes, model = cycle_durations()
        jobs = _jobs(items, active, self.start, minutes, 0, config)
        trials = ForecastTrials(jobs, len(active), self.start, deepcopy(config), stage_cv=model["stage_cv"])
        trials.config["stations"]["cutting"]["workers"] = 1
        _, _, dates, stats = trials.forecast(order.requested_date)
        self.assertEqual(stats["runs"], 200)
        self.assertGreater(dates["p80"], estimate.p80)
        self.assertEqual(dates["p80"].isoformat(), "2027-01-28")
        self.assertEqual(config["stations"]["cutting"]["workers"], 2)
