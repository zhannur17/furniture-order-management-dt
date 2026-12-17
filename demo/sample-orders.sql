-- Optional historical data for the showroom demonstration on 10 December 2026.
-- Start the API once to create its PostgreSQL schema before running this file.
DO $seed$
DECLARE
    samples public.furniture_orders[] := ARRAY(
        SELECT sample
        FROM jsonb_populate_recordset(NULL::public.furniture_orders, $orders$
[
  {
    "order_id": "ORD-2026-0001",
    "created_at": "2026-12-10T05:56:39.267993+00:00",
    "customer": {"name": "Showroom Demo", "contact": "showroom@example.test"},
    "requested_date": "2026-12-16",
    "items": [{"color": "RAL 9016", "finish": "painted", "options": ["soft_close_hinges"], "material": "laminated_chipboard", "quantity": 2, "product_type": "wardrobe", "dimensions_mm": {"depth": 600, "width": 1800, "height": 2200}}],
    "allow_backorder": false,
    "status": "in_production",
    "estimate": {"latest": "2026-12-16", "reasons": [{"note": "Longest planned operation at 9.0 hours.", "station": "painting", "effect_days": 1.12}], "earliest": "2026-12-15", "assessment": "on_time", "simulation": {"runs": 200, "seed": 42, "duration_seconds": 0.00163, "factory_state_time": "2026-12-10T05:56:39.267993Z"}, "most_likely": "2026-12-16", "material_ready_date": null, "probability_on_requested_date": 0.97},
    "comparison": null,
    "committed_date": "2026-12-16",
    "confirmed_at": "2026-12-10T05:56:39.401625+00:00",
    "completed_date": null
  },

  {
    "order_id": "ORD-2026-0002",
    "created_at": "2026-12-10T06:34:00.825683+00:00",
    "customer": {"name": "Defense Demo - comparison", "contact": null},
    "requested_date": "2026-12-16",
    "items": [{"color": "RAL 9016", "finish": "painted", "options": ["soft_close_hinges"], "material": "laminated_chipboard", "quantity": 2, "product_type": "wardrobe", "dimensions_mm": {"depth": 600, "width": 1800, "height": 2200}}],
    "allow_backorder": false,
    "status": "estimated",
    "estimate": {"latest": "2026-12-17", "reasons": [{"note": "1 booked orders require this station.", "station": "panel_cutting", "effect_days": 0.73}, {"note": "Longest planned operation at 9.0 hours.", "station": "painting", "effect_days": 1.12}], "earliest": "2026-12-16", "assessment": "at_risk", "simulation": {"runs": 200, "seed": 42, "duration_seconds": 0.00179, "factory_state_time": "2026-12-10T06:34:00.825683Z"}, "most_likely": "2026-12-16", "material_ready_date": null, "probability_on_requested_date": 0.56},
    "comparison": {"digital_twin": "2026-12-16", "b2_static_capacity_check": "2026-12-25", "b1_average_lead_time_plus_buffer": "2026-12-30"},
    "committed_date": null,
    "confirmed_at": null,
    "completed_date": null
  }
]
$orders$::jsonb) AS sample
    );
BEGIN
    LOCK TABLE public.furniture_orders IN SHARE ROW EXCLUSIVE MODE;
    IF EXISTS (SELECT FROM public.furniture_orders) THEN
        IF EXISTS (SELECT * FROM unnest(samples) EXCEPT SELECT * FROM public.furniture_orders) THEN
            RAISE EXCEPTION 'Sample import requires an empty table or both original sample orders.';
        END IF;
        RETURN;
    END IF;

    INSERT INTO public.furniture_orders SELECT * FROM unnest(samples);
    -- A previously used sequence may already be ahead of both historical IDs.
    IF (SELECT last_value <= 2 FROM public.furniture_order_number) THEN
        ALTER SEQUENCE public.furniture_order_number RESTART WITH 3;
    END IF;
END;
$seed$;
