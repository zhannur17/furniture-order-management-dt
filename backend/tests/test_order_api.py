"""Integration checks for a disposable API process with an isolated inventory."""

import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4


def sample_order():
    return {
        "customer": {"name": "Integration test", "contact": "showroom@example.test"},
        "requested_date": (datetime.now(UTC).date() + timedelta(days=365)).isoformat(),
        "items": [
            {
                "product_type": "wardrobe",
                "dimensions_mm": {"width": 900, "height": 2000, "depth": 500},
                "material": "laminated_chipboard",
                "finish": "painted",
                "color": "RAL9010",
                "quantity": 1,
                "options": ["soft_close_hinges"],
            }
        ],
    }


class OrderApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get("TEST_API_URL"):
            raise unittest.SkipTest("Set TEST_API_URL to the address of a running test instance with a disposable database.")
        cls.base_url = os.environ["TEST_API_URL"].rstrip("/")

    def request(self, method, path, body=None):
        data = body
        if body is not None and not isinstance(body, bytes):
            data = json.dumps(body).encode()
        request = Request(
            self.base_url + path, method=method, data=data,
            headers={"Content-Type": "application/json"},
        )
        try:
            response = urlopen(request, timeout=15)
        except HTTPError as error:
            response = error
        with response:
            raw = response.read().decode()
            if response.headers.get_content_type() == "application/json":
                return response.status, json.loads(raw)
            return response.status, raw

    def expect(self, status, method, path, body=None):
        actual, result = self.request(method, path, body)
        self.assertEqual(actual, status, f"{method} {path}: {result}")
        return result

    def test_swagger_catalog_and_factory(self):
        self.expect(200, "GET", "/health")
        self.assertIn("SwaggerUIBundle", self.expect(200, "GET", "/docs"))
        spec = self.expect(200, "GET", "/openapi.json")
        self.assertIn("P80", spec["info"]["description"])
        self.assertIn("200 SimPy trials", spec["info"]["description"])
        self.assertIn("post", spec["paths"]["/orders/estimate"])
        self.assertIn("put", spec["paths"]["/orders/{order_id}"])
        catalog = self.expect(200, "GET", "/catalog/products")
        self.assertIn("wardrobe", [p["product_type"] for p in catalog["products"]])
        factory = self.expect(200, "GET", "/factory/status")
        self.assertIn("painting", [s["station"] for s in factory["stations"]])

    def test_order_lifecycle_and_concurrent_confirmation(self):
        order = sample_order()
        draft = self.expect(200, "POST", "/orders/estimate?compare=true", order)
        self.assertEqual(draft["status"], "estimated")
        estimate = draft["estimate"]
        self.assertLessEqual(estimate["earliest"], estimate["most_likely"])
        self.assertLessEqual(estimate["most_likely"], estimate["latest"])
        self.assertEqual(draft["comparison"]["digital_twin"], estimate["p80"])
        self.assertEqual(estimate["simulation"]["runs"], 200)
        oid = draft["order_id"]
        path = f"/orders/{oid}"
        confirmation = {"order_id": oid, "committed_date": order["requested_date"]}

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(self.request, "POST", "/orders", confirmation) for _ in range(2)]
            responses = [future.result() for future in futures]
        self.assertEqual(sorted(status for status, _ in responses), [200, 201], responses)
        stored = self.expect(200, "GET", path)
        self.assertEqual(stored["estimate"], estimate)
        self.assertEqual(stored["committed_date"], order["requested_date"])
        self.assertEqual(stored["status"], "confirmed")
        listing = self.expect(200, "GET", "/orders?status=confirmed&limit=1&offset=0")
        self.assertEqual(listing["items"][0]["order_id"], oid)
        self.assertEqual(listing["items"][0]["p80"], estimate["p80"])
        self.assertGreaterEqual(listing["total"], 1)

        order["items"][0]["quantity"] = 2
        edited = self.expect(200, "PUT", path, order)
        self.assertEqual(edited["status"], "estimated")
        self.assertIsNone(edited["committed_date"])
        self.expect(201, "POST", "/orders", confirmation)
        self.expect(409, "PATCH", path + "/status", {"status": "completed"})
        self.expect(200, "PATCH", path + "/status", {"status": "in_production"})
        self.assertEqual(self.expect(409, "PUT", path, order)["error"]["code"], "order_locked")
        blocked = self.expect(409, "PATCH", path + "/status", {"status": "completed"})
        self.assertEqual(blocked["error"]["code"], "production_incomplete")
        self.assertEqual(self.expect(200, "GET", path)["status"], "in_production")
        self.assertEqual(self.expect(200, "GET", path + "/production")["current_stage"], "cutting")
        skipped = self.expect(409, "POST", path + "/production", {"action": "start", "stage": "packing"})
        self.assertEqual(skipped["error"]["code"], "invalid_stage_transition")

    def test_draft_requires_an_estimate_before_confirmation(self):
        order = sample_order()
        draft = self.expect(201, "POST", "/orders", order | {"status": "draft"})
        path = "/orders/" + draft["order_id"]
        self.assertEqual(self.expect(200, "GET", path)["status"], "draft")
        self.assertIsNone(draft["estimate"])
        self.expect(409, "POST", "/orders", {
            "order_id": draft["order_id"], "committed_date": order["requested_date"],
        })
        updated = self.expect(200, "PUT", path, order)
        self.assertEqual(updated["order_id"], draft["order_id"])
        self.assertEqual(updated["status"], "estimated")

    def test_invalid_requests(self):
        bad = self.expect(400, "POST", "/orders/estimate", b"{")
        self.assertEqual(bad["error"]["code"], "bad_request")
        order = sample_order()
        order["items"][0]["dimensions_mm"]["width"] = 4500
        invalid = self.expect(422, "POST", "/orders/estimate", order)
        self.assertEqual(invalid["error"]["code"], "invalid_order")
        self.assertTrue(invalid["error"]["details"])
        missing = self.expect(404, "GET", "/orders/" + uuid4().hex)
        self.assertEqual(missing["error"]["code"], "order_not_found")

    def test_profile_switch_requires_a_fresh_quote(self):
        # The dedicated test harness supplies a documented manual fixture.
        original = self.expect(200, "GET", "/factory/resources")
        self.assertTrue(original.get("confirmed_by_manager"))
        payload = sample_order() | {"allow_backorder": True}
        payload["items"] = [{
            "product_type": "chair", "material": "solid_wood", "finish": "painted",
            "dimensions_mm": {"width": 450, "height": 900, "depth": 450}, "quantity": 1,
        }]
        quote = self.expect(200, "POST", "/orders/estimate", payload)
        self.assertIsNotNone(quote["estimate"]["most_likely"])
        profile = self.expect(200, "POST", "/factory/profiles/wooden-chair-reference-v1/activate")
        try:
            before = self.expect(200, "GET", "/factory/status")["orders_in_progress"]
            confirmation = {"order_id": quote["order_id"], "committed_date": payload["requested_date"]}
            blocked = self.expect(409, "POST", "/orders", confirmation)
            self.assertEqual(blocked["error"]["code"], "estimate_stale")
            self.assertEqual(self.expect(200, "GET", "/factory/status")["orders_in_progress"], before)
            revised = self.expect(200, "PUT", "/orders/" + quote["order_id"], payload)
            self.assertEqual(revised["estimate"]["simulation"]["runs"], 200)
            self.assertEqual(revised["estimate"]["method"], "ml_simpy_hybrid")
            self.expect(201, "POST", "/orders", confirmation)
            self.assertEqual(self.expect(200, "GET", "/factory/status")["orders_in_progress"], before + 1)
        finally:
            self.expect(200, "PUT", "/factory/resources", original | {"revision": profile["revision"]})

    def test_catalog_p80_and_confirmation_on_composite_queue(self):
        original = self.expect(200, "GET", "/factory/resources")
        products = self.expect(200, "GET", "/catalog/products")["products"]
        self.assertEqual(len(products), 10)
        profile = self.expect(200, "POST", "/factory/profiles/wooden-chair-reference-v1/activate")
        try:
            for product in products:
                kind = product["product_type"]
                dimensions = {k: (v[0] + v[1]) // 2 for k, v in product["dimension_limits_mm"].items()}
                item = {"product_type": kind, "dimensions_mm": dimensions, "quantity": 1,
                        "finish": "painted", "material": product["materials"][0]}
                if kind == "dining_table":
                    item.update(quantity=7, dimensions_mm={"width": 2000, "height": 700, "depth": 600},
                                material="solid_wood", coating_min_drying_hours=24,
                                product_parameters={"seats": 4, "top_shape": "oval", "extendable": True})
                saved = self.expect(200, "POST", "/orders/estimate", sample_order() | {"items": [item]})
                path = "/orders/" + saved["order_id"]
                result = self.expect(200, "GET", path)["estimate"]
                self.assertEqual(result, saved["estimate"])
                self.assertEqual(result["simulation"]["runs"], 200)
                counts = result["simulation"]["completion_counts"]
                dates = sorted(day for day, count in counts.items() for _ in range(count))
                self.assertEqual(len(dates), 200)
                self.assertEqual(result["p80"], dates[159])
                if kind == "dining_table":
                    self.assertEqual(len(result["timeline"]), 49)
                    confirm = {"order_id": saved["order_id"], "committed_date": result["p80"]}
                    self.expect(201, "POST", "/orders", confirm)
                    tracking = self.expect(200, "GET", path + "/production")
                    self.assertEqual(tracking["drying_ambient_units"], 7)
                    self.assertEqual(tracking["drying_tunnel_units"], 0)
                    self.assertGreaterEqual(tracking["drying_stage_min_elapsed_hours"], 24)
        finally:
            self.expect(200, "PUT", "/factory/resources", original | {"revision": profile["revision"]})

    def test_reported_supply_survives_confirmation_and_prevents_early_start(self):
        original = self.expect(200, "GET", "/factory/resources")
        profile = self.expect(200, "POST", "/factory/profiles/wooden-chair-reference-v1/activate")
        try:
            payload = sample_order()
            payload["items"][0]["material_available_on"] = "2027-02-31"
            self.expect(422, "POST", "/orders/estimate", payload)
            release = (datetime.now(UTC).date() + timedelta(days=20)).isoformat()
            payload["items"][0]["material_available_on"] = release
            quoted = self.expect(200, "POST", "/orders/estimate", payload)
            estimate = quoted["estimate"]
            self.assertEqual(estimate["material_ready_date"], release)
            self.assertGreaterEqual(estimate["timeline"][0]["start"][:10], release)
            self.assertIsInstance(estimate["simulation"]["precision_target_met"], bool)
            oid = quoted["order_id"]
            self.expect(201, "POST", "/orders", {"order_id": oid, "committed_date": payload["requested_date"]})
            self.assertEqual(self.expect(200, "GET", "/orders/"+oid)["items"][0]["material_available_on"], release)
            self.expect(409, "POST", "/orders/"+oid+"/production", {"action":"start", "stage":"cutting"})
            status = self.expect(200, "GET", "/factory/status")
            self.assertTrue(all(0 <= s["utilization"] <= 1 for s in status["stations"]))
        finally:
            self.expect(200, "PUT", "/factory/resources", original | {"revision": profile["revision"]})

    def test_material_shortage_and_backorder(self):
        order = sample_order()
        item = order["items"][0]
        item.update(material="solid_wood", quantity=3)
        item["dimensions_mm"] = {"width": 3000, "height": 2800, "depth": 1000}
        shortage = self.expect(409, "POST", "/orders/estimate", order)
        self.assertEqual(shortage["error"]["code"], "material_shortage")
        order["allow_backorder"] = True
        draft = self.expect(200, "POST", "/orders/estimate", order)
        self.assertIn("materials", [r["station"] for r in draft["estimate"]["reasons"]])
        self.assertIsNotNone(draft["estimate"]["material_ready_date"])
        self.expect(201, "POST", "/orders", {
            "order_id": draft["order_id"], "committed_date": order["requested_date"],
        })
        path = "/orders/" + draft["order_id"] + "/status"
        self.expect(200, "PATCH", path, {"status": "in_production"})
        blocked = self.expect(409, "PATCH", path, {"status": "completed"})
        self.assertEqual(blocked["error"]["code"], "production_incomplete")

    def test_competing_confirmations_share_stock(self):
        order = sample_order()
        # The order consumes the four available MDF sheets.
        order["items"][0].update(material="mdf", quantity=2)
        drafts = [self.expect(200, "POST", "/orders/estimate", order) for _ in range(2)]
        flexible = self.expect(200, "POST", "/orders/estimate", order | {"allow_backorder": True})
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(self.request, "POST", "/orders", {
                    "order_id": draft["order_id"], "committed_date": order["requested_date"],
                })
                for draft in drafts
            ]
            results = [future.result() for future in futures]
        self.assertEqual(sorted(status for status, _ in results), [201, 409], results)
        confirmation = {"order_id": flexible["order_id"], "committed_date": order["requested_date"]}
        stale = self.expect(409, "POST", "/orders", confirmation)
        self.assertEqual(stale["error"]["code"], "estimate_stale")
        for draft, (status, result) in zip(drafts, results, strict=True):
            path = "/orders/" + draft["order_id"]
            if status == 409:
                self.assertEqual(result["error"]["code"], "material_shortage")
                self.assertEqual(self.expect(200, "GET", path)["status"], "estimated")
            else:
                self.expect(200, "PATCH", path + "/status", {"status": "in_production"})
                blocked = self.expect(409, "PATCH", path + "/status", {"status": "completed"})
                self.assertEqual(blocked["error"]["code"], "production_incomplete")
