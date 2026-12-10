"""Order contracts for the showroom API and its OpenAPI documentation."""

import re
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    ValidationInfo,
    field_validator,
)

from .catalog import PRODUCTS


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def valid_text(value: str) -> str:
    if "\x00" in value or any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise ValueError("Text must contain valid Unicode characters")
    return value


Name = Annotated[
    str, StringConstraints(min_length=1, max_length=160), AfterValidator(valid_text)
]
Text = Annotated[str, StringConstraints(max_length=250), AfterValidator(valid_text)]
ProductType = Literal["wardrobe", "kitchen_cabinet", "credenza", "bookcase"]


class Customer(ApiModel):
    name: Name
    contact: Text | None = None


class Dimensions(ApiModel):
    width: int = Field(strict=True, ge=300, le=3000)
    height: int = Field(strict=True, ge=300, le=2800)
    depth: int = Field(strict=True, ge=200, le=1000)


class Item(ApiModel):
    product_type: ProductType
    dimensions_mm: Dimensions
    material: str
    finish: str
    color: Text | None = None
    quantity: int = Field(strict=True, ge=1, le=50)
    options: list[str] = Field(default_factory=list, max_length=3)

    @field_validator("dimensions_mm")
    @classmethod
    def product_dimensions(cls, value: Dimensions, info: ValidationInfo) -> Dimensions:
        product = PRODUCTS.get(info.data.get("product_type"))
        if product:
            problems = []
            for axis, (low, high) in product["dimension_limits_mm"].items():
                size = getattr(value, axis)
                if not low <= size <= high:
                    message = f"{axis.capitalize()} must be between {low} and {high} mm"
                    problems.append(
                        {
                            "type": "value_error",
                            "loc": (axis,),
                            "input": size,
                            "ctx": {"error": ValueError(message)},
                        }
                    )
            if problems:
                raise ValidationError.from_exception_data("Dimensions", problems)
        return value

    @field_validator("material", "finish")
    @classmethod
    def product_choice(cls, value: str, info: ValidationInfo) -> str:
        product = PRODUCTS.get(info.data.get("product_type"))
        if product:
            choices = product[
                "materials" if info.field_name == "material" else "finishes"
            ]
            if value not in choices:
                raise ValueError(
                    f"{info.field_name.capitalize()} must be one of: {', '.join(choices)}"
                )
        return value

    @field_validator("options")
    @classmethod
    def allowed_options(cls, value: list[str], info: ValidationInfo) -> list[str]:
        product = PRODUCTS.get(info.data.get("product_type"))
        if len(set(value)) != len(value):
            raise ValueError("Each option may only be selected once")
        if product and not set(value).issubset(product["options"]):
            raise ValueError(f"Allowed options: {', '.join(product['options'])}")
        return value


class OrderStatus(StrEnum):
    draft = "draft"
    estimated = "estimated"
    confirmed = "confirmed"
    in_production = "in_production"
    completed = "completed"


def date_input(value: object) -> object:
    if (
        type(value) is date
        or isinstance(value, str)
        and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)
    ):
        return value
    raise ValueError("Use an ISO date in YYYY-MM-DD format")


def future_date(value: date) -> date:
    if value <= datetime.now(UTC).date():
        raise ValueError("Date must be later than today (UTC)")
    return value


FutureOrderDate = Annotated[
    date, BeforeValidator(date_input), AfterValidator(future_date)
]


ORDER_EXAMPLE = {
    "customer": {"name": "Demo Customer"},
    "requested_date": "2099-01-15",
    "items": [
        {
            "product_type": "wardrobe",
            "dimensions_mm": {"width": 2000, "height": 2400, "depth": 600},
            "material": "laminated_chipboard",
            "finish": "painted",
            "quantity": 2,
            "color": "RAL9010",
            "options": ["soft_close_hinges", "led_light"],
        }
    ],
}


class OrderInput(ApiModel):
    customer: Customer
    requested_date: FutureOrderDate
    items: list[Item] = Field(min_length=1, max_length=20)
    allow_backorder: bool = False

    model_config = ConfigDict(json_schema_extra={"examples": [ORDER_EXAMPLE]})


class Confirmation(ApiModel):
    order_id: Annotated[
        str, StringConstraints(min_length=1, max_length=64), AfterValidator(valid_text)
    ]
    committed_date: FutureOrderDate


class Reason(ApiModel):
    station: str
    effect_days: float
    note: str


class Simulation(ApiModel):
    runs: int
    seed: int
    factory_state_time: datetime
    duration_seconds: float


class Estimate(ApiModel):
    earliest: date
    most_likely: date
    latest: date
    probability_on_requested_date: float = Field(ge=0, le=1)
    assessment: Literal["on_time", "at_risk", "late"]
    material_ready_date: date | None = None
    reasons: list[Reason]
    simulation: Simulation


class Comparison(ApiModel):
    digital_twin: date
    b1_average_lead_time_plus_buffer: date
    b2_static_capacity_check: date


class OrderDetail(ApiModel):
    order_id: str
    customer: Customer
    requested_date: date
    items: list[Item]
    allow_backorder: bool = False
    status: OrderStatus
    estimate: Estimate | None = None
    comparison: Comparison | None = None
    created_at: datetime
    committed_date: date | None = None
    confirmed_at: datetime | None = None
    completed_date: date | None = None


class OrderSummary(ApiModel):
    order_id: str
    customer: str
    status: OrderStatus
    requested_date: date
    committed_date: date | None = None
    most_likely: date | None = None


class OrderPage(ApiModel):
    total: int
    items: list[OrderSummary]


class CatalogProduct(ApiModel):
    product_type: ProductType
    dimension_limits_mm: dict[str, tuple[int, int]]
    materials: list[str]
    finishes: list[str]
    options: list[str]


class Catalog(ApiModel):
    products: list[CatalogProduct]


class StationStatus(ApiModel):
    station: str
    utilization: float
    queue_length: int
    work_ahead_hours: float
    free_capacity_hours: float


class FactoryStatus(ApiModel):
    as_of: datetime
    stations: list[StationStatus]
    bottleneck: str | None
    orders_in_progress: int
