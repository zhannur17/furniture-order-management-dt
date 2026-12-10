"""Product choices shared by order validation and the public catalog."""


def _product(width, height, depth, materials, finishes, options):
    return {
        "dimension_limits_mm": {"width": width, "height": height, "depth": depth},
        "materials": materials,
        "finishes": finishes,
        "options": options,
    }


_BOARDS = ("laminated_chipboard", "mdf", "solid_wood")
_FINISHES = ("raw", "painted", "veneer", "laminated")
_HARDWARE = ("soft_close_hinges", "led_light")

PRODUCTS = {
    "wardrobe": _product(
        (300, 3000),
        (300, 2800),
        (200, 1000),
        _BOARDS,
        _FINISHES,
        (*_HARDWARE, "mirror_door"),
    ),
    "kitchen_cabinet": _product(
        (300, 1200),
        (300, 2400),
        (300, 700),
        ("laminated_chipboard", "mdf"),
        ("painted", "laminated"),
        _HARDWARE,
    ),
    "credenza": _product(
        (600, 3000),
        (500, 1000),
        (350, 700),
        _BOARDS,
        ("raw", "painted", "veneer"),
        _HARDWARE,
    ),
    "bookcase": _product(
        (300, 2000),
        (300, 2800),
        (200, 600),
        _BOARDS,
        _FINISHES,
        ("led_light",),
    ),
}


def get_catalog() -> dict:
    return {
        "products": [{"product_type": name, **spec} for name, spec in PRODUCTS.items()]
    }
