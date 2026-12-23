"""Engineering inputs for order planning. Coefficients are editable hypotheses.

The reference area and parts come from the original example wardrobe
(900 x 2000 x 500 mm, two doors, four shelves, one rail). No component
count or service factor below is a fitted feature of the operation model.
"""
from math import pi

from .catalog import normalize_parameters

VERSION = "catalog-workload-v2"
CHAIR_VERSION = "chair-workload-v3"
REFERENCE_AREA = 8.3
REFERENCE_PARTS = 12.0
# Planning settings only. Editing these values never changes a fitted RF.
CUTTING_FACTORS = {"laminated_chipboard": 1.0, "mdf": 1.05, "solid_wood": 1.15}
SHAPE_FACTORS = {"rectangular": 1.0, "round": 1.10, "oval": 1.15}
MOUNT_FACTORS = {"base": 1.0, "wall": 1.10, "tall": 1.15}
LAYOUT_FACTORS = {"straight": 1.0, "corner": 1.15, "u_shape": 1.30}
HARDWARE_FACTORS = {"soft_close_hinges": .05, "led_light": .20, "mirror_door": .10}
FIXED_SHARE = .15
CHAIR_AREA = .45 * .70 + .45 * .65 * .4 + 4 * .65 * .06


def construction(item, *, study_chair=False):
    kind = item["product_type"]
    p = normalize_parameters(kind, item.get("product_parameters", {}))
    w, h, d = (item["dimensions_mm"][k] / 1000 for k in ("width", "height", "depth"))
    drawers = p.get("drawer_count", 0)
    doors = p.get("door_count", 0)
    shelves = p.get("shelf_count", 0)
    complexity = 1.0
    shape = 1.0
    if study_chair and kind != "chair":
        raise ValueError("The historical chair experiment requires a chair.")
    if kind == "kitchen":
        base, wall, tall = p["base_units"], p["wall_units"], p["tall_units"]
        run = w + p.get("return_length_mm", 0) / 1000 * (2 if p["layout"] == "u_shape" else 1)
        span = run / (base + tall)
        # Scale the baseline module heights with the overall elevation.
        bh, wh, th = (.8 * h / 2.4, .7 * h / 2.4, 2.1 * h / 2.4)
        area = (base * (2 * bh * d + 3 * span * d + span * bh)
                + wall * (2 * wh * .35 + 3 * span * .35 + span * wh)
                + tall * (2 * th * d + 5 * span * d + span * th)
                + run * d + drawers * span * d * .4)
        parts = (base + wall + tall) * 7 + 5 * drawers + 1
        complexity = LAYOUT_FACTORS[p["layout"]]
        if p["countertop"] == "solid_wood":
            shape += (CUTTING_FACTORS["solid_wood"] - 1) * run * d / area
    elif kind in ("wardrobe", "kitchen_cabinet", "credenza", "bookcase", "chest_of_drawers"):
        sections = p.get("section_count", p.get("column_count", 1))
        back = int(p.get("back_panel", True))
        area = (2 * h * d + 2 * w * d + back * w * h + (w * h if doors else 0)
                + shelves * w * d + drawers * (w * d + 2 * .15 * (w + d))
                + (sections - 1) * h * d)
        parts = 4 + back + doors + shelves + 5 * drawers + p.get("hanging_sections", 0) + sections - 1
        if p.get("door_system") == "sliding":
            complexity *= 1.2
        if p.get("soft_close"):
            complexity *= 1 + HARDWARE_FACTORS["soft_close_hinges"]
        complexity *= MOUNT_FACTORS[p.get("mounting", "base")]
    elif kind == "dining_table":
        shape = SHAPE_FACTORS[p["top_shape"]]
        top_area = w * d * (1 if p["top_shape"] == "rectangular" else pi / 4)
        # Seats affect fit checks, independent of the supplied tabletop dimensions.
        # The leaf and slide kit add work only to an extendable table.
        parts = 5 + 4 * p["extendable"]
        area = top_area + 4 * h * .10 + (.25 * top_area if p["extendable"] else 0)
        complexity = shape * (1 + (p["seats"] - 4) * .025) * (1.2 if p["extendable"] else 1)
    elif kind == "chair":
        parts = 8 + 2 * p["armrests"] + 4 * (p["back_style"] == "slatted")
        area = w * d + w * h * .4 + 4 * h * .06
    elif kind == "desk":
        parts = 5 + 6 * p["pedestal_count"] + 5 * drawers
        area = w * d + 2 * h * d + drawers * w * d * .4 + p["pedestal_count"] * 2 * h * d
        if p["cable_management"]:
            complexity *= 1.1
    elif kind == "bed":
        parts = 6 + (16 if p["bed_base"] == "slats" else 1) + 5 * drawers + int(p["headboard"])
        area = (2 * d * .2 + 2 * w * .2 + w * d + drawers * w * d * .25
                + (w * h if p["headboard"] else 4 * h * .06))
    else:
        raise ValueError("No product construction profile")

    complexity *= 1 + sum(HARDWARE_FACTORS[k] for k in item.get("options", []))
    material = item["material"]
    if study_chair:
        # Freeze the v1 factors for the existing matched 36,000-order study.
        area = max(.25, area)
        surface = max(.25, area / REFERENCE_AREA)
        cutting = surface
        packing = max(.5, (area / REFERENCE_AREA) ** .5)
    else:
        # Retain setup work for small items without flattening differences in size.
        surface = FIXED_SHARE + (1 - FIXED_SHARE) * area / REFERENCE_AREA
        if kind == "chair":
            # One reference chair represents one job. Only relative dimensions
            # adjust the workload, without a second discount for product type.
            surface = FIXED_SHARE + (1 - FIXED_SHARE) * area / CHAIR_AREA
        material_factor = CUTTING_FACTORS[material]
        if kind == "chair":
            material_factor /= CUTTING_FACTORS["solid_wood"]
        cutting = surface * material_factor * shape
        packing = surface ** .5
    factors = {
        "cutting": cutting,
        "assembly": max(.25, parts / REFERENCE_PARTS) * complexity,
        "puttying": surface,
        "sanding": surface,
        "painting": surface,
        "drying": 1.0,
        "packing": packing,
    }
    return {
        "version": "prototype-bom-v1" if study_chair else CHAIR_VERSION if kind == "chair" else VERSION,
        "product_type": kind, "material": material, "finish": item["finish"],
        "area_m2": round(area, 4), "component_proxy": parts, "workload_factors": factors,
        "basis": "Explicit prototype geometry/component rules. NOT learned product effects.",
        "parameters": p,
    }
