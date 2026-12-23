"""Regression checks for the manager's existing product catalog."""
from datetime import datetime, timedelta
from itertools import combinations
import unittest

from app.catalog import PRODUCTS
from app.estimation import build_estimate
from app.factory_twin import ZONE
from app.ml_duration import learned_durations, unit_hours
from app.schemas import Item, OrderInput
from capacity_fixture import documented_test_resources


def catalog_item(kind, **changes):
    product = PRODUCTS[kind]
    middle = {key: (lo + hi) // 2 for key, (lo, hi) in product["dimension_limits_mm"].items()}
    return Item.model_validate({
        "product_type": kind, "dimensions_mm": middle, "quantity": 1,
        "material": product["materials"][0], "finish": "painted", **changes,
    })


def tables(**changes):
    return catalog_item("dining_table", **{
        "dimensions_mm": {"width": 2000, "height": 700, "depth": 600},
        "quantity": 7, "material": "solid_wood", "coating_min_drying_hours": 24,
        "product_parameters": {"seats": 4, "top_shape": "oval", "extendable": True},
        **changes,
    })


class WorkloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.minutes, _ = learned_durations()

    def work(self, item):
        return unit_hours(item.model_dump(), self.minutes)

    def test_catalog_axes_are_visible_in_service_times(self):
        for kind, product in PRODUCTS.items():
            item = catalog_item(kind)
            for axis in product["dimension_limits_mm"]:
                with self.subTest(kind=kind, axis=axis):
                    dimensions = item.dimensions_mm.model_dump()
                    dimensions[axis] += 10
                    changed = catalog_item(kind, dimensions_mm=dimensions)
                    self.assertNotEqual(self.work(item), self.work(changed))

    def test_configuration_choices_affect_work_before_rounding_to_dates(self):
        for kind, product in PRODUCTS.items():
            for field in product["parameters_schema"]:
                key = field["key"]
                condition = {k: opts[0] for k, opts in field.get("visible_when", {}).items()}
                if field["type"] == "integer":
                    values = [field["min"], field["max"]]
                elif field["type"] == "boolean":
                    values = [False, True]
                else:
                    values = [opt["value"] for opt in field["options"]]
                for first, second in combinations(values, 2):
                    with self.subTest(kind=kind, field=key, pair=(first, second)):
                        before = catalog_item(kind, product_parameters={**condition, key: first})
                        after = catalog_item(kind, product_parameters={**condition, key: second})
                        self.assertNotEqual(self.work(before), self.work(after))
            for material, other in combinations(product["materials"], 2):
                with self.subTest(kind=kind, materials=(material, other)):
                    self.assertNotEqual(self.work(catalog_item(kind, material=material)),
                                        self.work(catalog_item(kind, material=other)))
            for option in product["options"]:
                with self.subTest(kind=kind, option=option):
                    self.assertNotEqual(self.work(catalog_item(kind)),
                                        self.work(catalog_item(kind, options=[option])))

    def test_configured_rack_limits_apply_to_all_seven_tables(self):
        # This artificial inventory tests rack contention only. It is never a demo default.
        request = OrderInput(customer={"name": "Test"}, requested_date="2099-01-01",
                             items=[tables()], allow_backorder=True)
        when = datetime.fromisoformat("2026-12-18T11:18:17.138670+05:00")
        narrow, medium, wide = [
            build_estimate(request, [], when, resources=documented_test_resources(drying_racks=n))[0]
            for n in (1, 2, 7)
        ]
        self.assertGreater(narrow.scheduled_completion, medium.scheduled_completion)
        self.assertGreater(medium.scheduled_completion, wide.scheduled_completion)
        for result, capacity in ((narrow, 1), (medium, 2), (wide, 7)):
            self.assertEqual(len(result.timeline), 49)
            self.assertEqual(result.model_info["station_capacities"]["drying"], capacity)
            print(f"Seven tables, test slots {capacity}, last packing {result.scheduled_completion.isoformat()}")
            slots = []
            finishes = []
            for unit in range(1, 8):
                rows = [e for e in result.timeline if e["unit"] == unit]
                self.assertEqual([row["station"] for row in rows],
                                 ["cutting", "assembly", "puttying", "sanding",
                                  "painting", "drying", "packing"])
                paint_end = datetime.fromisoformat(rows[4]["finish"])
                pack_start = datetime.fromisoformat(rows[6]["start"])
                self.assertGreaterEqual(pack_start - paint_end, timedelta(hours=24))
                self.assertGreaterEqual(datetime.fromisoformat(rows[5]["start"]), paint_end)
                self.assertLessEqual(datetime.fromisoformat(rows[5]["finish"]), pack_start)
                self.assertGreaterEqual(rows[5]["hours"], 24)
                slots.extend([(rows[5]["start"], 1), (rows[5]["finish"], -1)])
                finishes.append(datetime.fromisoformat(rows[-1]["finish"]))
            occupied = 0
            for _, change in sorted(slots):
                occupied += change
                self.assertLessEqual(occupied, capacity)
            self.assertEqual(occupied, 0)
            self.assertEqual(result.scheduled_completion, max(finishes))

    def test_all_ten_routes_follow_the_requested_finish(self):
        self.assertEqual(len(PRODUCTS), 10)
        now = datetime(2026, 12, 18, 16, tzinfo=ZONE)
        for kind, product in PRODUCTS.items():
            for finish in product["finishes"]:
                with self.subTest(kind=kind, finish=finish):
                    item = catalog_item(kind, finish=finish)
                    request = OrderInput(customer={"name": "Test"}, requested_date="2099-01-01",
                                         items=[item], allow_backorder=True)
                    result, _ = build_estimate(request, [], now, resources=documented_test_resources())
                    events = result.timeline
                    self.assertEqual(result.p80, result.scheduled_completion.date())
                    self.assertEqual(result.scheduled_completion, datetime.fromisoformat(events[-1]["finish"]))
                    self.assertEqual(events[-1]["station"], "packing")
                    wet = finish in ("painted", "veneer")
                    for stage in ("painting", "drying"):
                        self.assertEqual(sum(row["station"] == stage for row in events), int(wet))
                    for row in events:
                        for seg in row["work_segments"]:
                            start, end = map(datetime.fromisoformat, (seg["start"], seg["finish"]))
                            self.assertLess(start.weekday(), 5)
                            self.assertEqual(start.date(), end.date())
                            self.assertGreaterEqual(start.hour, 9)
                            self.assertLessEqual(end, start.replace(hour=17, minute=0, second=0, microsecond=0))
                    if wet:
                        drying = events[-2]
                        self.assertTrue(drying["passive"])
                        self.assertGreaterEqual(drying["hours"], item.coating_min_drying_hours)

    def test_mixed_order_waits_for_slowest_unit_and_respects_longer_hold(self):
        now = datetime(2026, 12, 18, 12, tzinfo=ZONE)
        finishes = []
        for hold in (24, 120):
            request = OrderInput(customer={"name": "Test"}, requested_date="2099-01-01",
                                 items=[tables(coating_min_drying_hours=hold), catalog_item("desk", finish="raw")],
                                 allow_backorder=True)
            result, _ = build_estimate(request, [], now, resources=documented_test_resources(drying_racks=8))
            packed = [event for event in result.timeline if event["station"] == "packing"]
            self.assertEqual(len(packed), 8)
            self.assertEqual(result.scheduled_completion, max(datetime.fromisoformat(op["finish"]) for op in packed))
            finishes.append(result.scheduled_completion)
        self.assertGreater(finishes[1], finishes[0])
