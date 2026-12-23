"""PostgreSQL storage for the DIP-19 order workflow."""

import os
from collections.abc import Iterator
from datetime import date, datetime

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, Index, Sequence, String,
    create_engine, select, text,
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


engine = create_engine(
    database_url(), pool_pre_ping=True, connect_args={"connect_timeout": 5}
)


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
    customer: Mapped[dict] = mapped_column(JSONB)
    requested_date: Mapped[date] = mapped_column(Date)
    items: Mapped[list] = mapped_column(JSONB)
    allow_backorder: Mapped[bool] = mapped_column(Boolean)
    status: Mapped[str] = mapped_column(String)
    # SQL NULL marks drafts and omitted comparisons.
    estimate: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    comparison: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    committed_date: Mapped[date | None] = mapped_column(Date)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_date: Mapped[date | None] = mapped_column(Date)
    production: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True), nullable=True)


def initialize_schema() -> None:
    with engine.begin() as connection:
        # Multiple Uvicorn workers may start against the same empty database.
        connection.execute(text("SELECT pg_advisory_xact_lock(19019, 1)"))
        Base.metadata.create_all(connection)
        # Existing prototype orders have no recorded workshop events.
        # Keep them intact when preparing the schema for production tracking.
        connection.execute(text(
            "ALTER TABLE furniture_orders ADD COLUMN IF NOT EXISTS production JSONB"
        ))


def get_session() -> Iterator[Session]:
    with Session(engine, expire_on_commit=False) as session:
        yield session


def lock_workload(session: Session) -> None:
    # Confirmations on different rows compete for the same material stock.
    # The next statement sees committed changes after the previous holder exits.
    session.execute(text("SELECT pg_advisory_xact_lock(19019, 2)"))


def active_items(session: Session, exclude_id: str | None = None) -> list[list[dict]]:
    query = select(Order.items).where(Order.status.in_(("confirmed", "in_production")))
    if exclude_id is not None:
        query = query.where(Order.order_id != exclude_id)
    return list(session.scalars(query.order_by(Order.confirmed_at, Order.order_id)))
