"""The research quote must remain the deployed quote on a fixed active order."""
from datetime import date, timedelta
from statistics import fmean
import unittest

from experiments import v4
from experiments.baselines import StaticBook
from experiments.runner import observations
from app.estimation import build_estimate
from app.schemas import Item, OrderInput


class V4Tests(unittest.TestCase):
    def setUp(self):
        self.now = v4.CALENDAR.instant(2)
        self.item = v4.generate(seed=4, load=.85, count=1, warmup_days=0, capacity_per_day=7)[0]["item"]
        self.item.update(quantity=2, finish="painted", coating_min_drying_hours=48)

    def test_estimate_equivalence_and_clean_profile(self):
        queue = [[dict(self.item, _completed_stages=["cutting"])]]
        profile = v4.fitted()[0]
        order = OrderInput.model_construct(items=[Item.model_validate(self.item)], customer={"name": "Synthetic"},
                                           requested_date=date.max, allow_backorder=False)
        result, _ = build_estimate(order, queue, self.now, resources=profile)
        forecast = v4.prediction(self.item, queue, self.now)
        self.assertEqual(forecast["p80"], result.p80)
        self.assertGreaterEqual(forecast["p90"], forecast["p80"])
        self.assertEqual(result.simulation.runs, 200)
        v4.prediction(self.item, queue, self.now, cutters=1)
        self.assertEqual(profile, v4.reference_profile())

    def test_calendar_closures_and_open_days(self):
        self.assertEqual(self.now.date(), date(2027, 1, 5))
        for h in [0, 3, 8, 11, 16, 22, 24]:
            self.assertEqual(v4.CALENDAR.clock(v4.CALENDAR.instant(h)), h)
        self.assertEqual(v4.CALENDAR.instant(16).date(), date(2027, 1, 8))
        self.assertEqual(v4.CALENDAR.day(self.now, 3), date(2027, 1, 8))
        self.assertEqual(v4.CALENDAR.lead(self.now, v4.CALENDAR.instant(16)), 3)
        self.assertAlmostEqual(v4.CALENDAR.productive_hours("cutting"), 380 / 60)
        with self.assertRaises(ValueError):
            v4.CALENDAR.lead(self.now, self.now + timedelta(days=2))

    def test_static_capacity_and_workload(self):
        profile, minutes, _ = v4.fitted()
        book = StaticBook(profile, minutes, calendar=v4.CALENDAR)
        self.assertAlmostEqual(book.capacity["cutting"], 2 * 380 / 60)
        self.assertGreaterEqual(book.quote(self.now, self.item), 3)
        jobs = v4._jobs([self.item], [], self.now, minutes, 0, profile)
        for stage in ("assembly", "painting", "cutting"):
            self.assertAlmostEqual(book.backlog[stage], sum(j["hours"][stage] for j in jobs))

    def test_integer_capacity_changes_match_nominal_percentages(self):
        for pct in v4.DESIGN["perturbations_pct"]:
            crew = [v4.crew(rep, pct) for rep in range(1, 31)]
            self.assertTrue(set(crew) <= {1, 2, 3})
            self.assertAlmostEqual(fmean(crew), 2 * (1 + pct / 100))
        self.assertEqual(len(v4.DESIGN["sample_positions"]), 10)
        self.assertIn(v4.DESIGN["sensitivity_position"], v4.DESIGN["sample_positions"])

    def test_ambient_hold_respects_observation_boundary(self):
        start = self.now + timedelta(hours=1)
        traces = [[{"stage": "drying", "air_dry_start": start,
                    "finish": start + timedelta(hours=48)}]] * 2
        pending = observations(self.item, traces, self.now)[0]
        self.assertNotIn("_active_stage_not_before", pending)
        active = observations(self.item, traces, start)[0]
        self.assertEqual(active["_active_stage_not_before"], (start + timedelta(hours=48)).isoformat())

    def test_reject_sensitivity_label_change(self):
        row = dict(scenario="s", replication=1, order_id="order", actual_date=self.now.date())
        case = row | dict(mean=self.now.date(), p80=self.now.date(), p90=self.now.date())
        stress = row | dict(factor="reference", change_pct=0, cutters=2, predicted_date=self.now.date())
        changed = stress | dict(factor="cutting_crew", change_pct=-30, actual_date=self.now.date()+timedelta(days=1))
        with self.assertRaises(ValueError):
            list(v4.reports([case], [stress, changed]))

    def test_matched_streams_and_history_exclusion(self):
        normal, outcomes, seed, factory_seed = v4.stream("low", "normal", 1)
        stressed, _, other_seed, other_factory = v4.stream("low", "high", 1)
        history, _, _, _ = v4.stream("low", "normal", 0)
        self.assertEqual(normal, stressed)
        self.assertEqual(seed, other_seed)
        self.assertNotEqual(factory_seed, other_factory)
        self.assertEqual(sum(not r["warmup"] for r in normal), 200)
        self.assertEqual(sum(not r["warmup"] for r in history), 100)
        self.assertFalse(set(outcomes).intersection(o["id"] for o in history))
        self.assertTrue(all(r["arrival"].date() in v4.CALENDAR.days for r in normal))
