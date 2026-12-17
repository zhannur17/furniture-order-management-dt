"""Verify research inputs against the live item schema and the written plan."""
import sys
import unittest
from datetime import timedelta
from math import ceil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.ml_duration import ROUTE
from app.reference_profile import profile_scope_issues, reference_profile
from app.schemas import Item
from experiments.baselines import StaticBook, b1, station_finish
from experiments.generator import EPOCH, generate


CAPACITY = 960 / (35 * 11 / 12)


class GeneratorTests(unittest.TestCase):
    def test_seeded_catalog_orders_and_warmup(self):
        params = dict(load=0.85, count=200, warmup_days=20, capacity_per_day=CAPACITY)
        rows = generate(seed=17, **params)
        self.assertEqual(rows, generate(seed=17, **params))
        self.assertNotEqual(rows, generate(seed=18, **params))
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        self.assertEqual(sum(not row["warmup"] for row in rows), 200)
        self.assertGreater(len(rows), 200)
        cutoff = EPOCH + timedelta(weeks=4)
        self.assertEqual(rows, sorted(rows, key=lambda row: row["arrival"]))
        for row in rows:
            dt = row["arrival"]
            self.assertEqual(dt.tzinfo.key, "Asia/Almaty")
            self.assertLess(dt.weekday(), 5)
            self.assertTrue(9 <= dt.hour < 17)
            self.assertEqual(row["warmup"], dt < cutoff)
            self.assertEqual(Item.model_validate(row["item"]).model_dump(), row["item"])
        self.assertFalse(profile_scope_issues([row["item"] for row in rows]))
        self.assertEqual({r["item"]["quantity"] for r in rows}, set(range(1, 7)))
        self.assertEqual({r["item"]["coating_min_drying_hours"] for r in rows}, {0, 24, 48})

    def test_load_changes_arrival_rate_without_changing_order_mix(self):
        params = dict(seed=42, count=300, warmup_days=0, capacity_per_day=CAPACITY)
        low = generate(load=0.70, **params)
        high = generate(load=0.95, **params)
        self.assertEqual([r["item"] for r in low], [r["item"] for r in high])
        self.assertLess(high[-1]["arrival"], low[-1]["arrival"])
        self.assertEqual(high[:50], generate(load=0.95, **{**params, "count": 50}))

    def test_bad_rates_and_sizes_fail_before_generation(self):
        params = dict(seed=1, load=0.7, count=200, warmup_days=20, capacity_per_day=30)
        for overrides in ({"load": 0}, {"load": 70}, {"capacity_per_day": float("nan")},
                          {"capacity_per_day": 0}, {"count": -1}, {"warmup_days": -1}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                generate(**{**params, **overrides})


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.profile = reference_profile()
        self.minutes = dict.fromkeys(ROUTE, 1.0)
        self.item = {
            "product_type": "chair",
            "material": "solid_wood",
            "dimensions_mm": {"width": 450, "height": 900, "depth": 450},
            "quantity": 1, "finish": "painted", "coating_min_drying_hours": 24,
        }

    def test_b1_uses_fraction_of_history_then_rounds_once(self):
        self.assertEqual(b1([1, 2, 3, 4]), 3)
        self.assertEqual(b1([2, 5, 9]), 7)
        self.assertEqual(b1([10] * 100, buffer=0.30), 13)
        for bad in ([], [0], [1, -2], [False]):
            with self.subTest(history=bad), self.assertRaises(ValueError):
                b1(bad)

    def test_static_plan_hand_example(self):
        completion = 0
        for backlog, hours, expected in ((4, 4, 1), (6, 2, 1.25), (2, 4, 1.75)):
            completion = station_finish(completion, backlog, 8, hours)
            self.assertEqual(completion, expected)
        self.assertEqual(ceil(completion), 2)

    def test_whole_tunnel_cycles_and_external_hold(self):
        friday = EPOCH + timedelta(days=4)
        early = StaticBook(self.profile, self.minutes)
        self.assertEqual(early.quote(friday, dict(self.item, quantity=6,
                                                 coating_min_drying_hours=48)), 2)
        self.assertAlmostEqual(early.backlog["drying"], 25 / 60)
        late = StaticBook(self.profile, self.minutes)
        # Friday's remaining ten minutes cannot accommodate a cycle. The hold
        # starts on Monday morning and packing therefore finishes on Tuesday.
        self.assertEqual(late.quote(friday.replace(hour=16, minute=50), self.item), 3)
        bulk = StaticBook(self.profile, self.minutes)
        bulk.quote(friday, dict(self.item, quantity=51))
        self.assertAlmostEqual(bulk.backlog["drying"], 50 / 60)

    def test_work_book_depletes_once_during_open_hours_only(self):
        self.minutes["cutting"] = 240  # 1 hour per chair with the geometry rule.
        book = StaticBook(self.profile, self.minutes)
        first = EPOCH.replace(hour=16, minute=59)
        book.quote(first, dict(self.item, quantity=6))
        raw = dict(self.item, finish="raw", coating_min_drying_hours=0)
        second = EPOCH + timedelta(days=1, minutes=1)
        book.quote(second, raw)
        # Two open minutes passed on each lane. Drying has its own single lane.
        self.assertAlmostEqual(book.backlog["cutting"], 7 - 2 * 2 / 60)
        self.assertAlmostEqual(book.backlog["drying"], 23 / 60)
        self.assertEqual(book.quote(EPOCH + timedelta(weeks=2), raw), 1)
        self.assertEqual(book.backlog["drying"], 0)
        self.assertEqual(book.backlog["cutting"], 1)
        with self.assertRaises(ValueError):
            book.quote(first, raw)
