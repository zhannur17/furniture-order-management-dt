import unittest
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from emulator.factory import ZONE, _tunnel, simulate
from emulator.validation import diagnostics


MONDAY = datetime(2027, 1, 4, 9, tzinfo=ZONE)


def order(i, at=MONDAY, *, quantity=1, painted=True, hold=48):
    return {
        "id": str(i), "arrival": at,
        "item": {
            "product_type": "chair", "material": "solid_wood", "quantity": quantity,
            "finish": "painted" if painted else "raw",
            "coating_min_drying_hours": hold if painted else 0,
            "dimensions_mm": {"width": 450, "height": 850, "depth": 450},
            "product_parameters": {"armrests": True, "back_style": "slatted"},
        },
    }


class FactoryTests(unittest.TestCase):
    def test_stage_routes_and_last_unit_rule(self):
        results = simulate([order(1, quantity=3), order(2, painted=False)], seed=17, disturbance="none")
        painted, raw = results["1"], results["2"]
        self.assertEqual(painted["finish"], max(u[-1]["finish"] for u in painted["units"]))
        self.assertEqual(len(painted["units"]), 3)
        for trace in painted["units"]:
            self.assertEqual([op["stage"] for op in trace],
                             ["cutting", "assembly", "puttying", "sanding", "painting", "drying", "packing"])
            dry = trace[-2]
            self.assertEqual(dry["finish"] - dry["tunnel_finish"], timedelta(hours=48))
            self.assertGreaterEqual(trace[-1]["start"], dry["finish"])
        self.assertEqual([op["stage"] for op in raw["units"][0]], ["cutting", "assembly", "packing"])
        self.assertEqual(raw["counts"]["reworks"], 0)

    def test_tunnel_batches_capacity_and_weekend(self):
        friday = MONDAY + timedelta(days=4, hours=7, minutes=45)
        units = [dict(ready=friday, events=[], hold=12, counts={"tunnel_batches": 0})
                 for _ in range(51)]
        _tunnel(units)
        traces = [unit["events"][0] for unit in units]
        self.assertEqual(Counter(row["batch"] for row in traces), {1: 50, 2: 1})
        self.assertEqual(traces[0]["start"], MONDAY + timedelta(days=7))
        self.assertEqual(traces[0]["tunnel_finish"], traces[-1]["start"])
        self.assertEqual(traces[0]["finish"] - traces[0]["tunnel_finish"], timedelta(hours=24))
        self.assertEqual(sum(u["counts"]["tunnel_batches"] for u in units), 2)
        # A separate Friday batch can finish before close. The coating continues
        # to dry on Saturday and Sunday while the tunnel is no longer occupied.
        ready = MONDAY + timedelta(days=4, hours=7)
        one = [dict(ready=ready, events=[], hold=48, counts={"tunnel_batches": 0})]
        _tunnel(one)
        self.assertEqual(one[0]["ready"], ready + timedelta(minutes=25, hours=48))

    def test_queue_never_double_books_workers_or_machines(self):
        orders = [order(i, quantity=6, painted=i % 3 != 0) for i in range(120)]
        result = simulate(orders, seed=419, disturbance="high")
        resources = defaultdict(set)
        counts = Counter()
        for outcome in result.values():
            counts.update(outcome["counts"])
            for trace in outcome["units"]:
                earliest = outcome["material_ready"]
                for op in trace:
                    start, end = op["start"], op.get("tunnel_finish", op["finish"])
                    self.assertGreaterEqual(start, earliest)
                    self.assertGreater(end, start)
                    for when in (start, end):
                        self.assertLess(when.weekday(), 5)
                        self.assertGreaterEqual(when.hour, 9)
                        self.assertLessEqual(when.time(), MONDAY.replace(hour=17).time())
                    for resource in (op["worker"], op["machine"]):
                        if resource:
                            # Multiple chairs in one batch intentionally share an interval.
                            batch = op.get("batch")
                            if batch is None:
                                self.assertNotIn((start, end), resources[resource])
                            resources[resource].add((start, end))
                    earliest = op["finish"]
        for bookings in resources.values():
            intervals = sorted(bookings)
            for left, right in zip(intervals, intervals[1:]):
                self.assertLessEqual(left[1], right[0])
        for mechanism in ("breakdowns", "reworks", "material_delays", "setups", "tunnel_batches"):
            self.assertGreater(counts[mechanism], 0)

    def test_daily_setup_and_friday_cutoff(self):
        result = simulate([order(1, quantity=2)], seed=11, disturbance="normal")["1"]
        for trace in result["units"]:
            self.assertEqual(trace[0]["start"].time(), MONDAY.replace(minute=50).time())
        self.assertEqual(result["counts"]["setups"], 4)
        friday = MONDAY + timedelta(days=4, hours=7, minutes=55)
        cut = simulate([order(1, friday)], seed=2, disturbance="none")["1"]["units"][0][0]
        self.assertEqual(cut["finish"].weekday(), 0)
        self.assertAlmostEqual((cut["finish"] - MONDAY - timedelta(days=7)).total_seconds(),
                               cut["service_minutes"] * 60 - 300, places=5)

    def test_reproducible_history_is_not_affected_by_future_orders(self):
        prefix = [order(i, quantity=5) for i in range(12)]
        cutoff = MONDAY + timedelta(days=1, hours=3)
        future = [order(i + 12, cutoff, quantity=4) for i in range(12)]
        baseline = simulate(prefix, seed=182, disturbance="normal")
        self.assertEqual(baseline, simulate(prefix, seed=182, disturbance="normal"))
        self.assertNotEqual(baseline, simulate(prefix, seed=183, disturbance="normal"))
        combined = simulate(prefix + future, seed=182, disturbance="normal")
        for oid, outcome in baseline.items():
            for before, after in zip(outcome["units"], combined[oid]["units"]):
                self.assertEqual([op for op in before if op["start"] < cutoff],
                                 [op for op in after if op["start"] < cutoff])

    def test_invalid_inputs_fail_explicitly(self):
        for orders in ([order(1), order(1)], [order(1, MONDAY.replace(tzinfo=None))],
                       [order(1, quantity=0)], [order(1, hold=0)],
                       [order(1, MONDAY + timedelta(hours=1)), order(2)]):
            with self.assertRaises(ValueError):
                simulate(orders, seed=1, disturbance="normal")
        with self.assertRaises(ValueError):
            simulate([], seed=1, disturbance="unknown")

    def test_ks_reserves_half_the_machine_measurements(self):
        rows = diagnostics()["checks"]
        self.assertEqual({row["stage"]: row["n_per_group"] for row in rows},
                         {"cutting": 76, "assembly": 38, "painting": 57})
        self.assertTrue(all(0 <= row["p_value"] <= 1 for row in rows))
