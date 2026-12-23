"""Integrity checks for the separate UPC-based experiment, DIP-25."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from itertools import pairwise
import json
from pathlib import Path
import unittest

from emulator.independent import (
    CLOSED, MACHINES, NOMINAL_CHAIRS_PER_DAY, PROFILE, ROUTES, SERVICE, ZONE,
    _advance, simulate,
)
from emulator.validate_upc import diagnostics


START = datetime(2027, 1, 4, 9, tzinfo=ZONE)


def order(i, when=START, quantity=1, painted=True, hold=48):
    return dict(id=str(i), arrival=when, item=dict(product_type="chair", material="solid_wood",
                finish="painted" if painted else "raw", quantity=quantity,
                coating_min_drying_hours=hold if painted else 0))


class ExternalChairTests(unittest.TestCase):
    def test_dap_reconciliation_and_staff(self):
        # UPC pp. 54–56. The book includes no measured packing time.
        steps = ROUTES[True]
        self.assertEqual(len({step[1] for step in steps}), 7)
        self.assertEqual(len(MACHINES), 4)
        self.assertAlmostEqual(sum(v[3] for v in steps), 27)
        self.assertAlmostEqual(sum(v[4] for v in steps), 130.4)
        self.assertAlmostEqual(sum(SERVICE[n]+m+w for n, _, _, m, w in steps)-SERVICE["pack"], 229.1)
        self.assertAlmostEqual(NOMINAL_CHAIRS_PER_DAY, 390 / 54)
        self.assertEqual(sum(len(v) for v in PROFILE["seconds_for_diagnostic_only"].values()), 108)

    def test_opening_lunch_daily_setup_and_closures(self):
        # Monday 4 and Thursday 7 January are closed in the project calendar.
        self.assertEqual(_advance(START, 390), START + timedelta(days=1, hours=8))
        self.assertEqual(_advance(START, 391), START + timedelta(days=2, minutes=31))
        self.assertEqual(_advance(START, 211), START + timedelta(days=1, hours=5, minutes=1))
        self.assertEqual(_advance(START, 781), START + timedelta(days=4, minutes=31))
        self.assertEqual(_advance(START, 1171), START + timedelta(days=7, minutes=31))

    def test_raw_and_coated_routes_hold_and_terminal_event(self):
        results = simulate([order(1, quantity=10), order(2, painted=False)], seed=1, disturbance="none")
        coated, raw = results["1"], results["2"]
        self.assertEqual(coated["finish"], max(u[-1]["finish"] for u in coated["units"]))
        for trace in coated["units"]:
            self.assertEqual([s["stage"] for s in trace],
                ["cutting", "assembly", "puttying", "sanding", "painting", "drying", "packing"])
            air = trace[-2]
            self.assertEqual(air["air_dry_start"], trace[-3]["finish"])
            self.assertEqual(air["finish"] - air["start"], timedelta(hours=48))
            self.assertGreaterEqual(trace[-1]["start"], air["finish"])
            self.assertIsNone(air["worker"])
        self.assertEqual([s["stage"] for s in raw["units"][0]], ["cutting","assembly","packing"])
        self.assertEqual(raw["counts"]["air_dry_holds"], 0)

    def test_disruptions_single_lane_reentry_and_nonoverlap(self):
        results = simulate([order(i, quantity=6) for i in range(100)], seed=101, disturbance="high")
        counts = Counter()
        bookings = defaultdict(list)
        saw = set()
        for outcome in results.values():
            counts.update(outcome["counts"])
            for trace in outcome["units"]:
                earliest = outcome["material_ready"]
                for event in trace:
                    self.assertGreaterEqual(event["start"], earliest)
                    earliest = event["finish"]
                    for operation in event.get("operations", []):
                        start, end = operation["start"], operation["finish"]
                        self.assertNotIn(start.date(), CLOSED)
                        self.assertLess(start.weekday(), 5)
                        self.assertGreaterEqual(start.hour * 60 + start.minute, 570)
                        self.assertNotEqual(start.hour, 13)
                        self.assertLess(start.hour, 17)
                        self.assertEqual(end, _advance(start, operation["service_minutes"] +
                                                       operation["repair_minutes"]))
                        bookings[operation["worker"]].append((start, end))
                        if operation["machine"] == "circular_saw":
                            saw.add(operation["operation"])
        self.assertEqual(saw, {"straight_cut", "tenon"})
        self.assertEqual(len(bookings), 7)
        for periods in bookings.values():
            for earlier, later in pairwise(sorted(periods)):
                self.assertLessEqual(earlier[1], later[0])
        for event in ("breakdowns", "reworks", "material_delays", "setups", "air_dry_holds"):
            self.assertGreater(counts[event], 0)

    def test_determinism_and_causality(self):
        prefix = [order(1, quantity=3)]
        expected = simulate(prefix, seed=840, disturbance="normal")
        self.assertEqual(expected, simulate(prefix, seed=840, disturbance="normal"))
        self.assertNotEqual(expected, simulate(prefix, seed=841, disturbance="normal"))
        later = order(2, expected["1"]["finish"]+timedelta(minutes=1))
        self.assertEqual(expected["1"], simulate(prefix+[later], seed=840, disturbance="normal")["1"])

    def test_unsupported_inputs_rejected(self):
        wrong = order(3)
        wrong["item"]["product_type"] = "table"
        for stream in ([order(1),order(1)], [wrong], [order(1, hold=0)], [order(1, quantity=0)],
                       [order(1, START.replace(tzinfo=None))], [order(1, START+timedelta(days=1)),order(2)]):
            with self.assertRaises(ValueError):
                simulate(stream, seed=42, disturbance="high")
        with self.assertRaises(ValueError):
            simulate([], seed=123, disturbance="typo")

    def test_ks_and_frozen_evidence(self):
        check = diagnostics()
        self.assertEqual(len(check["checks"]), 9)
        self.assertEqual(check["pooled_descriptive"]["n_observed"], 54)
        stored = json.loads((Path(__file__).parents[1] / "ks-upc.json").read_text(encoding="utf8"))
        self.assertEqual({r["operation"] for r in check["checks"]}, set(PROFILE["seconds_for_diagnostic_only"]))
        for row, other in zip(check["checks"], stored["checks"]):
            self.assertEqual(row["operation"], other["operation"])
            self.assertEqual(row["n_observed"], 6)
            self.assertLessEqual(row["p_value"], row["p_holm"])
            self.assertLessEqual(row["p_holm"], 1)
            self.assertAlmostEqual(row["ks_distance"], other["ks_distance"])
            self.assertAlmostEqual(row["p_value"], other["p_value"], places=6)
