# Order API and production workflow

**Author** — Ayazhan Orynbasar

Use the combined project for the manager workflow. Interactive documentation is at `/docs` on the standalone backend or `/api/docs` in the Windows preview. Prefix all paths below with `/api` when calling through the local preview or web proxy. The API stores estimates, confirmed dates and production events separately.

## Manager workflow

| Request | Purpose |
|---|---|
| `GET /catalog/products` | Load valid product-specific dimensions, options, materials and finishes. |
| `GET /factory/resources` | Inspect the current inventory, evidence and revision. |
| `GET /factory/profiles` | List available reference profiles and the current selection. |
| `POST /factory/profiles/wooden-chair-reference-v1/activate` | Explicitly select the composite wooden-chair scenario and its separate queue. |
| `PUT /factory/resources` | Save a reviewed manual inventory with an evidence note, confirmation and current revision. |
| `POST /orders/estimate` | Validate and store a quote. It does not reserve materials or machines. |
| `POST /orders` | Create a draft from full input plus `status=draft`, or confirm an existing estimate. |
| `GET /orders` | Filter by status, sort and paginate. |
| `GET /orders/{order_id}` | Read the current order, estimate and production state. |
| `PUT /orders/{order_id}` | Re-estimate an editable order. A revised commitment needs explicit confirmation. |
| `PATCH /orders/{order_id}/status` | Move a confirmed order to production. Completion requires the finished route. |
| `GET /orders/{order_id}/production` | Read the next allowed action, time gates and completed stages. |
| `POST /orders/{order_id}/production` | Record one ordered start or completion event. |
| `GET /factory/status` | Read active workload for the selected workshop. |
| `GET /health` | Check database access. |

## Request a date

With the wooden-chair reference active, submit the following illustrative payload to `POST /orders/estimate`. Choose a requested date in the future.

```json
{
  "customer": {"name": "Demo workshop customer"},
  "requested_date": "2099-02-03",
  "items": [{
    "product_type": "chair",
    "dimensions_mm": {"width": 450, "height": 900, "depth": 450},
    "material": "solid_wood",
    "finish": "painted",
    "quantity": 12,
    "coating_min_drying_hours": 48,
    "product_parameters": {"armrests": true, "back_style": "solid"}
  }]
}
```

The response supplies an `order_id`, `status=estimated` and an `estimate`. The trained model supplies operation durations. The deterministic SimPy schedule uses the selected resources, pending orders, shifts, batch tunnel and external hold. The final packing timestamp is `scheduled_completion`. Its workshop date is `most_likely`. For compatible clients, `earliest` and `latest` repeat that one date and `probability_on_requested_date` is null. The requested date is a constraint. It cannot change the simulated finish. The deadline plan explains feasibility and conditions. Workshop schedules use Asia/Almaty and timestamps include offsets.

If the inventory is missing or the profile cannot support the requested product, the result explains the gap with no completion date. A wardrobe cannot take the drying capacity of the chair scenario. The optional manual-workshop demo request `?compare=true` retains historical illustrative rules. The [experimental B1 and B2](../experiments/INPUTS.md) use a separate history and an evolving nominal order book in the offline runner.

## Confirm and report actual progress

Send the returned identifier and an agreed future date to `POST /orders`. The date must accommodate the current queue. This example uses a placeholder identifier.

```json
{"order_id": "ORD-2026-0001", "committed_date": "2099-02-03"}
```

Confirmation checks the current workshop and materials. A duplicate with the same date returns 200. A new confirmation returns 201. The manager must request a new estimate after switching between the research profile and a manual inventory. Once production begins, editing is locked.

Read the next action from `GET /orders/{order_id}/production`. Send the indicated action to the same path with POST, such as the following.

```json
{"action": "start", "stage": "cutting"}
```

Record completion only after the whole order has finished that stage. Painted chairs pass through cutting, assembly, puttying, sanding, painting, drying and packing. Raw chairs bypass the coating sequence. The application enforces stage order and a minimum drying interval. The reference profile uses shift-bound tunnel cycles followed by at least 24 hours of external holding, extended by any longer specified coating floor. Packing must finish before the order is complete. The 3D workshop shows saved employee reports separately from calculated times.

## Error handling and verification

Malformed JSON returns 400. Unknown orders return 404. Out-of-range inputs return 422. Conflicts such as `estimate_stale`, `date_before_schedule`, `material_shortage`, `invalid_stage_transition`, `drying_not_finished` or `production_incomplete` return 409. Read `error.code`, `error.message` and `error.details` before retrying.

Run the [isolated HTTP tests](../backend/README.md#tests) against a temporary inventory. They reserve synthetic materials and switch profiles on a test server. The [research runner](../experiments/README.md) stores its synthetic records in separate files. It never edits orders in the manager database.
