"""Furniture order API. Run from backend/ with uvicorn app.main:app."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import Body, Depends, FastAPI, Path, Query, Response
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Discriminator, Tag
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from .catalog import get_catalog
from .db import (
    Order, active_items, engine, get_session, initialize_schema, lock_workload,
    order_number,
)
from .errors import ErrorEnvelope, OrderError, install_handlers
from .estimation import build_estimate, check_materials, factory_status
from .schemas import (
    ORDER_EXAMPLE, Catalog, Confirmation, FactoryStatus, OrderDetail, OrderInput,
    OrderPage, OrderStatus,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_schema()
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(
    title="Furniture Order Management API",
    version="0.1.0",
    description=(
        "DIP-19 showroom prototype. Estimate a furniture order, confirm the promised "
        "date, then track it through production. Dates and timestamps use UTC."
    ),
    lifespan=lifespan,
    responses={
        code: {"model": ErrorEnvelope, "description": description}
        for code, description in (
            (400, "Malformed request"), (404, "Unknown resource"),
            (409, "Stock or order state conflict"), (422, "Invalid request fields"),
            (503, "Database unavailable"),
        )
    },
)
install_handlers(app)
DB = Annotated[Session, Depends(get_session)]
OrderId = Annotated[str, Path(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9-]+$")]
DRAFT_EXAMPLE = {**ORDER_EXAMPLE, "status": "draft"}


class Draft(OrderInput):
    status: Literal["draft"]
    model_config = ConfigDict(json_schema_extra={"examples": [DRAFT_EXAMPLE]})


def order_action(value) -> str:
    status = value.get("status") if isinstance(value, dict) else getattr(value, "status", None)
    return "draft" if status == "draft" else "confirmation"


SaveRequest = Annotated[
    Annotated[Draft, Tag("draft")] | Annotated[Confirmation, Tag("confirmation")],
    Discriminator(order_action),
    Body(openapi_examples={
        "confirm": {
            "summary": "Confirm an existing estimate",
            "description": "Replace order_id with the ID returned by POST /orders/estimate.",
            "value": {"order_id": "ORD-2026-0001", "committed_date": "2099-01-15"},
        },
        "draft": {"summary": "Save a new draft", "value": DRAFT_EXAMPLE},
    }),
]


class ProductionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["in_production", "completed"]


class Health(BaseModel):
    status: Literal["ok"]


SortField = Literal[
    "created_at", "-created_at", "requested_date", "-requested_date",
    "committed_date", "-committed_date",
]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def get_order(session: Session, order_id: str, *, lock: bool = False) -> Order:
    order = session.get(Order, order_id, with_for_update=lock)
    if order is None:
        raise OrderError(404, "order_not_found", f"Order {order_id} was not found.")
    return order


def new_order(session: Session, now: datetime) -> Order:
    number = session.scalar(order_number.next_value())
    order = Order(order_id=f"ORD-{now.year}-{number:04d}", created_at=now)
    session.add(order)
    return order


def set_order_input(order: Order, payload: OrderInput) -> None:
    order.customer = payload.customer.model_dump(mode="json")
    order.requested_date = payload.requested_date
    order.items = [item.model_dump(mode="json") for item in payload.items]
    order.allow_backorder = payload.allow_backorder


def set_estimate(order: Order, payload: OrderInput, active, now, compare: bool) -> None:
    estimate, comparison = build_estimate(payload, active, now, compare=compare)
    set_order_input(order, payload)
    order.status = "estimated"
    order.estimate = estimate.model_dump(mode="json")
    order.comparison = jsonable_encoder(comparison)
    order.committed_date = None
    order.confirmed_at = None


@app.get("/health", tags=["System"], response_model=Health)
def health(session: DB):
    """Verify that the API can query PostgreSQL."""
    session.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/catalog/products", tags=["Catalog"], response_model=Catalog)
def products():
    """Return the product-specific dimensions, finishes, materials and options."""
    return get_catalog()


@app.get("/factory/status", tags=["Factory"], response_model=FactoryStatus)
def factory(session: DB):
    """Calculate station load from confirmed orders and work in production."""
    return factory_status(active_items(session), utc_now())


@app.post("/orders/estimate", tags=["Orders"], response_model=OrderDetail)
def estimate_order(payload: OrderInput, session: DB, compare: bool = False):
    """Validate an order and store its estimate without reserving materials."""
    now = utc_now()
    with session.begin():
        active = active_items(session)
        order = new_order(session, now)
        set_estimate(order, payload, active, now, compare)
    return order


@app.post(
    "/orders", tags=["Orders"], response_model=OrderDetail, status_code=201,
    responses={200: {"model": OrderDetail, "description": "Confirmation already saved"}},
)
def save_order(payload: SaveRequest, session: DB, response: Response):
    """Confirm a saved estimate with a committed date or save a draft order."""
    with session.begin():
        now = utc_now()
        if isinstance(payload, Draft):
            order = new_order(session, now)
            set_order_input(order, payload)
            order.status = "draft"
            return order

        lock_workload(session)
        order = get_order(session, payload.order_id, lock=True)
        if order.status == "confirmed" and order.committed_date == payload.committed_date:
            response.status_code = 200
            return order
        if order.status != "estimated":
            raise OrderError(409, "invalid_transition", "Only an estimated order can be confirmed.")
        shortages = check_materials(order.items, active_items(session), now, order.allow_backorder)
        ready_date = max((short["next_delivery_date"] for short in shortages), default=None)
        quoted_date = order.estimate.get("material_ready_date")
        if ready_date and (quoted_date is None or ready_date > quoted_date):
            raise OrderError(
                409, "estimate_stale",
                "Material availability changed. Re-estimate this order before confirming.",
            )
        order.status = "confirmed"
        order.committed_date = payload.committed_date
        order.confirmed_at = now
    return order


@app.get("/orders", tags=["Orders"], response_model=OrderPage)
def list_orders(
    session: DB,
    status: OrderStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=2_147_483_647)] = 0,
    sort: SortField = "-created_at",
):
    """Return a page of order summaries and the total number matching the filter."""
    # The count and the page must describe the same snapshot during concurrent writes.
    session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    filters = [] if status is None else [Order.status == status.value]
    total = session.scalar(select(func.count()).select_from(Order).where(*filters))
    sort_column = getattr(Order, sort.lstrip("-"))
    ordering = sort_column.desc() if sort.startswith("-") else sort_column.asc()
    query = select(
        Order.order_id, Order.customer["name"].astext.label("customer"),
        Order.status, Order.requested_date, Order.committed_date,
        Order.estimate["most_likely"].astext.label("most_likely"),
    ).where(*filters).order_by(ordering.nulls_last(), Order.order_id).offset(offset).limit(limit)
    return {"total": total, "items": session.execute(query).mappings().all()}


@app.get("/orders/{order_id}", tags=["Orders"], response_model=OrderDetail)
def read_order(order_id: OrderId, session: DB):
    """Read the full digital order and the estimate saved with it."""
    return get_order(session, order_id)


@app.put("/orders/{order_id}", tags=["Orders"], response_model=OrderDetail)
def replace_order(order_id: OrderId, payload: OrderInput, session: DB, compare: bool = False):
    """Replace an editable order and estimate it again. Confirm the revised date separately."""
    with session.begin():
        lock_workload(session)
        order = get_order(session, order_id, lock=True)
        if order.status in {"in_production", "completed"}:
            raise OrderError(409, "order_locked", "Production has started. The order is locked.")
        active = active_items(session, exclude_id=order_id)
        set_estimate(order, payload, active, utc_now(), compare)
    return order


@app.patch("/orders/{order_id}/status", tags=["Orders"], response_model=OrderDetail)
def update_status(order_id: OrderId, payload: ProductionUpdate, session: DB):
    """Move a confirmed order into production, then mark it completed."""
    with session.begin():
        lock_workload(session)
        order = get_order(session, order_id, lock=True)
        if order.status == payload.status:
            return order
        previous = {"in_production": "confirmed", "completed": "in_production"}
        if order.status != previous[payload.status]:
            raise OrderError(
                409, "invalid_transition", f"Cannot move from {order.status} to {payload.status}."
            )
        order.status = payload.status
        if payload.status == "completed":
            order.completed_date = utc_now().date()
    return order
