"""Run inside the advisor API container. Seed only an empty demonstration database."""
from datetime import date, datetime, timedelta, timezone
from http.client import HTTPConnection
import json

PROFILE = "wooden-chair-reference-v1"


def api(path, payload=None, method=None):
    conn = HTTPConnection("127.0.0.1", 8000, timeout=90)
    try:
        conn.request(method or ("GET" if payload is None else "POST"), path,
                     json.dumps(payload) if payload is not None else None,
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        data = response.read()
        if response.status not in (200, 201):
            raise RuntimeError(f"{path} returned {response.status} {data[:300]!r}")
        return json.loads(data)
    finally:
        conn.close()


def quote(label, quantity, painted, wanted):
    item = {"product_type": "chair", "material": "solid_wood", "quantity": quantity,
            "dimensions_mm": {"width": 450, "height": 650, "depth": 700},
            "finish": "painted" if painted else "raw",
            "product_parameters": {"back_style": "solid", "armrests": True}}
    if painted:
        item["coating_min_drying_hours"] = 48
    order = api("/orders/estimate", {"customer": {"name": "Demo - " + label},
                                     "items": [item], "requested_date": wanted.isoformat()})
    prediction = order["estimate"]
    if not (prediction.get("p80") and prediction["method"] == "ml_simpy_hybrid"
            and prediction["simulation"]["runs"] == 200
            and prediction["production_summary"]["units"] == quantity):
        raise RuntimeError("Expected an order-level model and SimPy forecast")
    print(order["order_id"], label, prediction["p80"], len(prediction["timeline"]), "events")
    return order


def confirm(order):
    return api("/orders", {"order_id": order["order_id"],
                           "committed_date": max(order["requested_date"], order["estimate"]["p80"])})


def main():
    if len(api("/catalog/products")["products"]) != 10:
        raise RuntimeError("Expected the complete ten-product catalog")
    config = api("/factory/resources")
    current = api("/orders")
    if current["total"]:
        print("Existing database retained. Orders:", current["total"])
        if config.get("profile_id") != PROFILE:
            print("The existing workshop uses a different configuration. No settings changed.")
        return
    if config["revision"] == 0:
        config = api("/factory/profiles/" + PROFILE + "/activate", {})
    if config.get("profile_id") != PROFILE:
        raise RuntimeError("Preserving the existing workshop settings. Use an empty advisor project.")
    today = datetime.now(timezone.utc).date()
    # This quote is intentionally left unconfirmed to keep the demonstration queue small.
    quote("Bulk estimate", 1000, True, max(date(2027, 2, 3), today + timedelta(days=8)))
    painted = confirm(quote("Painted chairs", 4, True, today + timedelta(days=14)))
    route = "/orders/" + painted["order_id"] + "/production"
    state = api(route)
    if state["can_start"]:
        api(route, {"action": "start", "stage": "cutting"})
    else:
        print("Outside the shift. Use Calculated route for a preview.")
    confirm(quote("Unfinished chairs", 2, False, today + timedelta(days=10)))
    if api("/orders")["total"] != 3:
        raise RuntimeError("Check the demo order list")


if __name__ == "__main__":
    main()
