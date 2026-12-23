"""Persist orders and production events in PostgreSQL or the local SQLite preview."""

import os
from copy import deepcopy
from collections.abc import Iterator
from datetime import date, datetime

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, Index, Sequence, String, JSON,
    create_engine, select, text, inspect,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


def database_url() -> str:
    url = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://furniture:furniture@127.0.0.1:5432/furniture",
    )
    scheme, _, address = url.partition("://")
    if scheme in {"postgres", "postgresql"}:
        return f"postgresql+psycopg://{address}"
    return url


LOCAL_SQLITE = database_url().startswith("sqlite")
engine = create_engine(database_url(), pool_pre_ping=True, connect_args={"check_same_thread": False, "timeout": 15} if LOCAL_SQLITE else {"connect_timeout": 5})
JSON_VALUE = JSON if LOCAL_SQLITE else JSONB


class Base(DeclarativeBase):
    pass


order_number = Sequence("furniture_order_number", metadata=Base.metadata)


class Order(Base):
    __tablename__ = "furniture_orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'estimated', 'confirmed', 'in_production', 'completed')"
        ),
        CheckConstraint(
            "(status IN ('confirmed', 'in_production', 'completed')) "
            "= (committed_date IS NOT NULL AND confirmed_at IS NOT NULL)"
        ),
        CheckConstraint("(status = 'completed') = (completed_date IS NOT NULL)"),
        CheckConstraint("(status = 'draft') = (estimate IS NULL)"),
        Index("ix_furniture_orders_status_created", "status", "created_at"),
    )

    order_id: Mapped[str] = mapped_column(String, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    customer: Mapped[dict] = mapped_column(JSON_VALUE)
    requested_date: Mapped[date] = mapped_column(Date)
    items: Mapped[list] = mapped_column(JSON_VALUE)
    allow_backorder: Mapped[bool] = mapped_column(Boolean)
    status: Mapped[str] = mapped_column(String)
    # SQL NULL marks drafts and omitted comparisons.
    estimate: Mapped[dict | None] = mapped_column(JSON_VALUE(none_as_null=True))
    comparison: Mapped[dict | None] = mapped_column(JSON_VALUE(none_as_null=True))
    committed_date: Mapped[date | None] = mapped_column(Date)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_date: Mapped[date | None] = mapped_column(Date)
    production: Mapped[dict | None] = mapped_column(JSON_VALUE(none_as_null=True), nullable=True)


def initialize_schema() -> None:
    with engine.begin() as connection:
        # Multiple Uvicorn workers may start against the same empty database.
        if not LOCAL_SQLITE:
            connection.execute(text("SELECT pg_advisory_xact_lock(19019, 1)"))
        Base.metadata.create_all(connection)
        # create_all preserves existing tables; add the nullable document without
        # deleting or backfilling any existing order or execution timestamps.
        if 'production' not in {column['name'] for column in inspect(connection).get_columns('furniture_orders')}:
            connection.execute(text('ALTER TABLE furniture_orders ADD COLUMN production ' + ('JSON' if LOCAL_SQLITE else 'JSONB')))
        if LOCAL_SQLITE:
            connection.execute(text("CREATE TABLE IF NOT EXISTS local_order_counter (id INTEGER PRIMARY KEY, value INTEGER NOT NULL)"))
            connection.execute(text("INSERT OR IGNORE INTO local_order_counter (id,value) VALUES (1,0)"))


def get_session() -> Iterator[Session]:
    with Session(engine, expire_on_commit=False) as session:
        yield session


def lock_workload(session: Session) -> None:
    # Confirmations on different rows compete for the same material stock.
    # The next statement sees committed changes after the previous holder exits.
    if LOCAL_SQLITE:
        # SQLite ignores SELECT FOR UPDATE. Take the write reservation before
        # checking inventory so concurrent clients cannot both claim it.
        connection = session.connection()
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
    else:
        session.execute(text("SELECT pg_advisory_xact_lock(19019, 2)"))


def active_items(session: Session, exclude_id: str | None = None, *, profile_id: str | None = None, exclude_profiles: bool = False) -> list[list[dict]]:
    query = select(Order).where(Order.status.in_(("confirmed", "in_production")))
    if profile_id is not None:
        query=query.where(Order.estimate['model_info']['resource_configuration']['profile_id'].as_string()==profile_id)
    if exclude_profiles:
        query=query.where(Order.estimate['model_info']['resource_configuration']['profile_id'].as_string().is_(None))
    if exclude_id is not None:
        query = query.where(Order.order_id != exclude_id)
    result=[]
    for order in session.scalars(query.order_by(Order.confirmed_at, Order.order_id)):
        items=deepcopy(order.items)
        production=order.production or {}
        completed=[]
        active=None
        # Only a contiguous, explicitly completed prefix is removed from queue
        # demand. A legacy "in production" status alone proves no completion.
        for stage in production.get('stages',[]):
            if stage.get('status')=='completed' and active is None:
                completed.append(stage['stage'])
            else:
                active=stage if stage.get('status')=='active' else None
                break
        for item in items:
            item['_completed_stages']=completed
            item['_active_stage']=active.get('stage') if active else None
            item['_active_stage_started_at']=active.get('started_at') if active else None
            item['_active_stage_not_before']=active.get('not_before') if active else None
        result.append(items)
    return result
