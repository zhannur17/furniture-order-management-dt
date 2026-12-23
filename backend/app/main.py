"""Furniture order API. Run from backend/ with uvicorn app.main:app."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated, Literal
from types import SimpleNamespace

from fastapi import Body, Depends, FastAPI, Path, Query, Response
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Discriminator, Tag
from sqlalchemy import func, select, text, case, and_, literal, or_
from sqlalchemy.orm import Session

from .catalog import get_catalog
from .factory_resources import FactoryResourcesInput, load_resources, save_resources, ResourceRevisionConflict,activate_reference
from .db import (
    LOCAL_SQLITE, Order, active_items as stored_active_items, engine, get_session, initialize_schema, lock_workload,
    order_number,
)
from .errors import ErrorEnvelope, OrderError, install_handlers
from .estimation import build_estimate, check_materials, factory_status, missing_capacity_estimate
from .forecast_accuracy import forecast_accuracy
from .factory_resources import is_documented, resource_path
from .reference_profile import is_reference_profile,reference_profile,PROFILE_ID
from .production import (
    apply_action, mark_in_production, refresh_snapshot, require_all_completed,
)
from .schemas import (
    ORDER_EXAMPLE, Catalog, Confirmation, FactoryStatus, OrderDetail, OrderInput,
    OrderPage, OrderStatus, Item,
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
    version="0.2.0",
    description=(
        "Estimate final packing for the complete order, review the P80 date, "
        "confirm a commitment and record production stages. The research profile "
        "combines Random Forest operation times with 200 SimPy trials. "
        "Workshop dates use Asia/Almaty. Timestamps include their offset."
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


class StageUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal['start','complete','assign']
    stage: Literal['cutting','assembly','puttying','sanding','painting','drying','packing']
    resource_ids: list[str] | None = None


class Health(BaseModel):
    status: Literal["ok"]


SortField = Literal[
    "created_at", "-created_at", "requested_date", "-requested_date",
    "committed_date", "-committed_date",
]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def active_items(session,exclude_id=None):
    config=load_resources()
    return stored_active_items(session,exclude_id=exclude_id,profile_id=PROFILE_ID if is_reference_profile(config) else None,exclude_profiles=not is_reference_profile(config))


def get_order(session: Session, order_id: str, *, lock: bool = False) -> Order:
    order = session.get(Order, order_id, with_for_update=lock)
    if order is None:
        raise OrderError(404, "order_not_found", f"Order {order_id} was not found.")
    return order


def suppress_unverified_quote(order):
    """Keep stored history intact, but do not return old hypothetical dates as forecasts."""
    saved=order.estimate
    if saved and (not is_documented(load_resources()) or not is_documented((saved.get('model_info') or {}).get('resource_configuration') or {})):
        blocked=missing_capacity_estimate(order.requested_date,order.items,utc_now())
        order.estimate=blocked.model_dump(mode='json')
        order.comparison=None


def public_order(order):
    # Mask a detached response, never overwrite archived JSON in the ORM/DB.
    value=SimpleNamespace(**OrderDetail.model_validate(order,from_attributes=True).model_dump(mode='python'))
    suppress_unverified_quote(value)
    return vars(value)


def new_order(session: Session, now: datetime) -> Order:
    number = session.scalar(text("UPDATE local_order_counter SET value=value+1 WHERE id=1 RETURNING value")) if LOCAL_SQLITE else session.scalar(order_number.next_value())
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
    # Editable re-estimation starts a new plan; actual in-production orders are
    # locked by replace_order, so recorded execution history cannot be erased.
    order.production = None
    refresh_snapshot(order, now)


def validate_committed_date(order, active, now, committed_date):
    """Recheck capacity at commitment time, including previously saved inputs."""
    # The requested date was validated at creation; it may have passed since then.
    # Rebuilding it through the public future-date validator would raise a 500.
    payload = OrderInput.model_construct(
        customer=order.customer, requested_date=order.requested_date,
        items=[Item.model_validate(item) for item in order.items],
        allow_backorder=order.allow_backorder,
    )
    current, _ = build_estimate(payload, active, now)
    if current.p80 is None:
        raise OrderError(409,'capacity_data_missing',"A date cannot be committed: the data do not establish this workshop's capacity.")
    if committed_date < current.p80:
        raise OrderError(409, "date_before_schedule",
                         f"The current P80 date is {current.p80}. Refresh the forecast or choose a later date.")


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


@app.get("/factory/forecast-accuracy", tags=["Factory"])
def factory_forecast_accuracy(session: DB):
    """Compare saved P80 with manually recorded packing dates by version.

    A positive bias means later packing. Records can include demos and are
    neither verified factory observations nor training examples.
    """
    return forecast_accuracy(session, utc_now())


@app.get('/factory/resources',tags=['Factory'])
def factory_resources():
    """Return documented inventory inputs, or unknown counts without numeric defaults."""
    try:return load_resources()
    except (ValueError,OSError) as exc:
        raise OrderError(503,'factory_configuration_unavailable','Could not read workshop resource settings.') from exc


@app.get('/factory/profiles',tags=['Factory'])
def published_factory_profiles():
    return {'profiles':[reference_profile()],'active_profile_id':load_resources().get('profile_id')}


@app.post('/factory/profiles/{profile_id}/activate',tags=['Factory'])
def activate_factory_profile(profile_id: str):
    if profile_id!=PROFILE_ID:raise OrderError(404,'profile_not_found','Profile not found.')
    try:return activate_reference()
    except OSError as exc:
        raise OrderError(503,'factory_configuration_unavailable','Could not save the profile selection.') from exc



@app.put('/factory/resources',tags=['Factory'])
def update_factory_resources(payload: FactoryResourcesInput):
    """Apply manager-reviewed counts; existing saved quotes are not silently changed."""
    try:return save_resources(payload.model_dump())
    except ResourceRevisionConflict as exc:
        raise OrderError(409,'resource_configuration_changed',str(exc)) from exc
    except ValueError as exc:
        raise OrderError(422,'factory_configuration_invalid',str(exc)) from exc
    except OSError as exc:
        raise OrderError(503,'factory_configuration_unavailable','Could not save workshop resource settings.') from exc


@app.post("/orders/estimate", tags=["Orders"], response_model=OrderDetail)
def estimate_order(payload: OrderInput, session: DB, compare: bool = False):
    """Validate an order and store its estimate without reserving materials."""
    now = utc_now()
    with session.begin():
        active = active_items(session)
        order = new_order(session, now)
        set_estimate(order, payload, active, now, compare)
    return public_order(order)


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
            refresh_snapshot(order, now)
            return public_order(order)

        lock_workload(session)
        order = get_order(session, payload.order_id, lock=True)
        if order.status == "confirmed" and order.committed_date == payload.committed_date:
            response.status_code = 200
            refresh_snapshot(order, now)
            return public_order(order)
        if order.status != "estimated":
            raise OrderError(409, "invalid_transition", "Only an estimated order can be confirmed.")
        saved = ((order.estimate or {}).get("model_info") or {}).get("resource_configuration") or {}
        current = load_resources()
        if not is_documented(saved) or is_reference_profile(saved) != is_reference_profile(current):
            raise OrderError(409, "estimate_stale", "Re-estimate this order in the selected workshop before confirming.")
        if not order.estimate.get("p80"):
            raise OrderError(409, "estimate_stale", "Calculate a P80 forecast before confirming this saved estimate.")
        if payload.committed_date < datetime.fromisoformat(order.estimate["p80"]).date():
            raise OrderError(409, "date_before_schedule", "Select the P80 date or later, or refresh the forecast.")
        validate_committed_date(order, active_items(session), now, payload.committed_date)
        shortages = [] if is_reference_profile(load_resources()) else check_materials(order.items, active_items(session), now, order.allow_backorder)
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
        refresh_snapshot(order, now)
    return public_order(order)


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
    if not LOCAL_SQLITE:
        session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    filters = [] if status is None else [Order.status == status.value]
    total = session.scalar(select(func.count()).select_from(Order).where(*filters))
    sort_column = getattr(Order, sort.lstrip("-"))
    ordering = sort_column.desc() if sort.startswith("-") else sort_column.asc()
    documented=and_(literal(is_documented(load_resources())),Order.estimate['model_info']['resource_configuration']['evidence_note'].as_string().is_not(None),
                    or_(Order.estimate['model_info']['resource_configuration']['confirmed_by_manager'].as_boolean()==True,
                        and_(Order.estimate['model_info']['resource_configuration']['profile_id'].as_string()==PROFILE_ID,
                             Order.estimate['model_info']['resource_configuration']['profile_digest'].as_string()==reference_profile()['profile_digest'])))
    query = select(
        Order.order_id, Order.customer["name"].as_string().label("customer"),
        Order.status, Order.requested_date, Order.committed_date,
        case((and_(Order.estimate["model_info"]["resource_configuration"]["profile_id"].as_string() == PROFILE_ID,
                   Order.estimate["model_info"]["forecast_version"].as_string().is_(None)), True),
             else_=False).label("archived_forecast"),
        case((documented,Order.estimate["most_likely"].as_string()),else_=None).label("most_likely"),
        case((documented,Order.estimate["p80"].as_string()),else_=None).label("p80"),
        Order.production["current_stage"].as_string().label("production_stage"),
        case((documented,Order.estimate['deadline_plan']['requested_date_feasible'].as_boolean()),else_=None).label('requested_date_feasible'),
        case((documented,Order.estimate['deadline_plan']['recommended_commitment'].as_string()),else_=None).label('recommended_commitment'),
    ).where(*filters).order_by(ordering.nulls_last(), Order.order_id).offset(offset).limit(limit)
    return {"total": total, "items": session.execute(query).mappings().all()}


@app.get("/orders/{order_id}", tags=["Orders"], response_model=OrderDetail)
def read_order(order_id: OrderId, session: DB):
    """Read the full digital order and the estimate saved with it."""
    order = get_order(session, order_id)
    refresh_snapshot(order, utc_now())
    return public_order(order)


@app.get('/orders/{order_id}/production', tags=['Production'])
def read_production(order_id: OrderId, session: DB):
    """Read order-level manager reports, distinct from predicted per-unit times."""
    order = get_order(session, order_id)
    return refresh_snapshot(order, utc_now())


@app.post('/orders/{order_id}/production', tags=['Production'])
def change_production(order_id: OrderId, payload: StageUpdate, session: DB):
    """Record a staff update. Optional named assignments share the workload lock."""
    with session.begin():
        lock_workload(session)
        order = get_order(session, order_id, lock=True)
        others = ()
        if payload.resource_ids:
            others = session.scalars(select(Order.production).where(
                Order.status == 'in_production', Order.order_id != order_id,
                Order.estimate['model_info']['resource_configuration']['profile_id'].as_string() == PROFILE_ID,
            ))
        result = apply_action(order, payload.action, payload.stage, utc_now(),
                              resource_ids=payload.resource_ids, other_reports=others)
    return result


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
    return public_order(order)


@app.patch("/orders/{order_id}/status", tags=["Orders"], response_model=OrderDetail)
def update_status(order_id: OrderId, payload: ProductionUpdate, session: DB):
    """Move a confirmed order into production, then mark it completed."""
    with session.begin():
        lock_workload(session)
        order = get_order(session, order_id, lock=True)
        if order.status == payload.status:
            refresh_snapshot(order, utc_now())
            return public_order(order)
        previous = {"in_production": "confirmed", "completed": "in_production"}
        if order.status != previous[payload.status]:
            raise OrderError(
                409, "invalid_transition", f"Cannot move from {order.status} to {payload.status}."
            )
        now=utc_now()
        if payload.status == "completed":
            require_all_completed(order)
            order.status = 'completed'
            order.completed_date = now.date()
            refresh_snapshot(order, now)
        else:
            mark_in_production(order, now)
    return public_order(order)
