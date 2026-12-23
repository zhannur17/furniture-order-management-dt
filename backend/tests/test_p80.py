"""DIP-21 / DIP-27. Checks for the full manager pipeline on the demo profile."""
from collections import defaultdict
from datetime import datetime, timedelta
import unittest

from app.catalog import PRODUCTS
from app.estimation import build_estimate
from app.factory_twin import ZONE
from app.forecast_runs import summarize
from app.reference_profile import reference_profile
from app.schemas import OrderInput
from test_catalog_workload import catalog_item, tables


class P80Tests(unittest.TestCase):
    start = datetime(2026, 12, 18, 11, 18, 17, 138670, tzinfo=ZONE)

    def estimate(self, items, queue=None):
        request = OrderInput(customer={"name": "P80 verification"}, requested_date="2099-01-01",
                             items=items, allow_backorder=True)
        return build_estimate(request, queue or [], self.start, resources=reference_profile())[0]

    def assert_quantiles(self, result):
        samples = result.simulation
        days = sorted(day for day, count in samples.completion_counts.items() for _ in range(count))
        self.assertEqual(len(days), 200)
        self.assertEqual(samples.runs, 200)
        self.assertGreater(samples.distinct_completions, 1)
        self.assertEqual((days[9], days[99], days[159], days[189]),
                         (result.earliest, result.most_likely, result.p80, result.latest))
        self.assertEqual(result.p80.isoformat(), result.deadline_plan["recommended_commitment"])
        self.assertEqual(result.p80, result.scheduled_completion.date())
        last = max(datetime.fromisoformat(row["finish"]) for row in result.timeline if row["station"] == "packing")
        self.assertEqual(result.scheduled_completion, last)
        self.assertEqual(samples.p80_interval_days, (days[148], days[171]))
        lo, hi = samples.p80_interval_times
        self.assertEqual((lo.date(), hi.date()), samples.p80_interval_days)
        self.assertEqual(samples.p80_interval_hours, (hi-lo).total_seconds() / 3600)
        self.assertEqual(samples.precision_target_met, hi-lo <= timedelta(hours=12))

    def test_interval_uses_elapsed_hours_including_shutdowns(self):
        for hours in [12, 12.001, 72]:
            values = [self.start]*160 + [self.start + timedelta(hours=hours)]*40
            _, dates, diagnostic = summarize(values, self.start.date())
            self.assertEqual(dates['p80'], self.start.date())
            self.assertEqual(diagnostic['precision_target_met'], hours <= 12)
            self.assertAlmostEqual(diagnostic['p80_interval_hours'], hours)

    def test_ties_weekends_and_first_day_at_eighty_percent(self):
        friday = self.start
        monday = friday + timedelta(days=3)
        for count, expected in [(159, monday), (160, friday)]:
            completions = [monday] * (200 - count) + [friday] * count
            selected, dates, _ = summarize(completions, friday.date())
            self.assertEqual(dates["probability_on_requested_date"], count / 200)
            self.assertEqual(dates["p80"], expected.date())
            self.assertEqual(completions[selected], expected)
            self.assertLess(dates["most_likely"], dates["latest"])
        with self.assertRaises(ValueError):
            summarize(completions[:-1], friday.date())

    def test_all_products_on_research_workshop(self):
        self.assertEqual(len(PRODUCTS), 10)
        for kind in PRODUCTS:
            with self.subTest(kind=kind):
                item = tables() if kind == "dining_table" else catalog_item(kind)
                estimate = self.estimate([item])
                self.assert_quantiles(estimate)
                self.assertEqual(estimate.model_info["model"], "RandomForestRegressor")
                self.assertTrue(estimate.model_info["conditional_forecast"])
                holds = [op for op in estimate.timeline if op["station"] == "drying" and op["passive"]]
                self.assertEqual(len(holds), item.quantity)
                self.assertTrue(all(op["hours"] >= item.coating_min_drying_hours for op in holds))
                self.assertTrue(all(op["phase"] == ("post_cure" if kind == "chair" else "ambient")
                                    for op in holds))

    def test_seven_tables_mixed_with_chairs_and_active_queue(self):
        chair = catalog_item("chair", material="solid_wood", quantity=3)
        queued = chair.model_dump()
        queued.update(quantity=4, _completed_stages=["cutting"])
        estimate = self.estimate([tables(), chair], [[queued]])
        self.assert_quantiles(estimate)
        self.assertEqual(estimate.model_info["backlog_units"], 4)
        self.assertGreater(estimate.simulation.disruption_runs, 0)
        self.assertEqual(estimate.production_summary["units"], 10)
        events = defaultdict(list)
        occupied = defaultdict(list)
        for row in estimate.timeline:
            events[row["item_index"], row["unit"]].append(row)
            for segment in row["work_segments"]:
                start, end = map(datetime.fromisoformat, (segment["start"], segment["finish"]))
                self.assertEqual(start.date(), end.date())
                self.assertLess(start.weekday(), 5)
                self.assertGreaterEqual(start.hour, 9)
                self.assertLessEqual(end, start.replace(hour=17, minute=0, second=0, microsecond=0))
                for token in (segment["worker_id"], row["device_id"]):
                    if token:
                        occupied[token, start.date()].append((start, end))
        for slots in occupied.values():
            slots.sort()
            self.assertTrue(all(a[1] <= b[0] for a, b in zip(slots, slots[1:])))
            self.assertLessEqual(sum((b - a).total_seconds() for a, b in slots), 8 * 3600 + .000001)
        for idx, count in [(0, 7), (1, 3)]:
            for unit in range(1, count + 1):
                rows = events[idx, unit]
                self.assertEqual([r.get("phase") for r in rows if r["station"] == "drying"],
                                 ["ambient"] if idx == 0 else ["tunnel", "post_cure"])
                self.assertEqual(rows[-1]["station"], "packing")
                self.assertGreaterEqual(rows[-2]["hours"], 24 if idx == 0 else 48)
                self.assertTrue(all(a["finish"] <= b["start"] for a, b in zip(rows, rows[1:])))
