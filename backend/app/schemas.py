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
    model_validator,
)

from .catalog import PRODUCTS, normalize_parameters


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
ProductType = Literal['wardrobe','kitchen','kitchen_cabinet','credenza','bookcase','dining_table','chair','desk','bed','chest_of_drawers']


class Customer(ApiModel):
    name: Name
    contact: Text | None = None


class Dimensions(ApiModel):
    width: int = Field(strict=True, ge=300, le=12000)
    height: int = Field(strict=True, ge=300, le=3000)
    depth: int = Field(strict=True, ge=200, le=2400)


class Item(ApiModel):
    product_type: ProductType
    dimensions_mm: Dimensions
    material: str
    material_available_on: date | None = Field(default=None, exclude_if=lambda day: day is None)
    finish: str
    color: Text | None = None
    quantity: int = Field(strict=True, ge=1, le=5000)
    options: list[str] = Field(default_factory=list, max_length=3)
    product_parameters: dict = Field(default_factory=dict)
    coating_min_drying_hours: float | None = Field(default=None,ge=0,le=720,allow_inf_nan=False)

    @field_validator("material_available_on", mode="before")
    @classmethod
    def material_date(cls, value):
        if value is None:
            return value
        day = date.fromisoformat(date_input(value)) if isinstance(value, str) else date_input(value)
        if day.year > 2100:
            raise ValueError("Material release must be within the planning horizon through 2100")
        return day

    @model_validator(mode='after')
    def configure_product(self):
        self.product_parameters=normalize_parameters(self.product_type,self.product_parameters)
        coated=self.finish in ('painted','veneer')
        if self.coating_min_drying_hours is None:
            self.coating_min_drying_hours=48.0 if self.finish=='painted' else 24.0 if coated else 0.0
        if coated and self.coating_min_drying_hours<=0:
            raise ValueError('Supply a positive technology-specific minimum drying time for the finish.')
        if not coated:self.coating_min_drying_hours=0.0
        return self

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

    @model_validator(mode='after')
    def local_unit_limit(self):
        if sum(item.quantity for item in self.items)>5000:
            raise ValueError('The local prototype supports at most 5000 items in one order.')
        return self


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
    engine: str = "legacy"
    mode: str = "legacy"
    runs: int
    seed: int | None = None
    factory_state_time: datetime
    duration_seconds: float
    distinct_completions: int | None = None
    distinct_dates: int | None = None
    disruption_runs: int | None = None
    delayed_delivery_runs: int | None = None
    completion_counts: dict[date, int] | None = None
    p80_interval_days: tuple[date, date] | None = None
    p80_interval_times: tuple[datetime, datetime] | None = None
    p80_interval_hours: float | None = Field(default=None, ge=0)
    precision_target_met: bool | None = None
    p80_rank: int | None = None
    representative_run: int | None = None


class Estimate(ApiModel):
    method: str = "legacy_saved_estimate"
    scheduled_completion: datetime | None = None
    timeline: list[dict] = Field(default_factory=list)
    model_info: dict | None = None
    production_summary: dict | None = None
    deadline_plan: dict | None = None
    earliest: date | None = None
    most_likely: date | None = None
    p80: date | None = None
    latest: date | None = None
    probability_on_requested_date: float | None = Field(default=None, ge=0, le=1)
    assessment: Literal["on_time", "at_risk", "late", "insufficient_data"]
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
    production: dict | None = None


class OrderSummary(ApiModel):
    archived_forecast: bool = False
    order_id: str
    customer: str
    status: OrderStatus
    requested_date: date
    committed_date: date | None = None
    most_likely: date | None = None
    p80: date | None = None
    production_stage: str | None = None
    requested_date_feasible: bool | None = None
    recommended_commitment: date | None = None


class OrderPage(ApiModel):
    total: int
    items: list[OrderSummary]


class CatalogProduct(ApiModel):
    product_type: ProductType
    dimension_limits_mm: dict[str, tuple[int, int]]
    materials: list[str]
    finishes: list[str]
    options: list[str]
    title: str
    dimension_labels: dict[str,str]
    parameters_schema: list[dict]


class Catalog(ApiModel):
    products: list[CatalogProduct]


class StationStatus(ApiModel):
    station: str
    utilization: float | None
    queue_length: int
    work_ahead_hours: float | None
    free_capacity_hours: float | None


class FactoryStatus(ApiModel):
    as_of: datetime
    stations: list[StationStatus]
    bottleneck: str | None
    orders_in_progress: int
    profile_info: dict | None = None
    configuration_status: str = 'documented_inputs'
    missing_data: list[str] = Field(default_factory=list)
