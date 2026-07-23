from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from odoo_sync.infrastructure.database.base import Base

if TYPE_CHECKING:
    from odoo_sync.infrastructure.database.models.contact import Contact
    from odoo_sync.infrastructure.database.models.product import Product


class SaleOrder(Base):
    __tablename__ = "sale_orders"
    __table_args__ = (
        CheckConstraint("total_amount >= 0", name="total_amount_non_negative"),
        UniqueConstraint("odoo_id", name="uq_sale_orders_odoo_id"),
        Index("ix_sale_orders_odoo_id", "odoo_id"),
        Index("ix_sale_orders_order_date", "order_date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    odoo_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    order_number: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("contacts.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    order_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    odoo_write_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    customer: Mapped[Contact] = relationship(
        back_populates="sale_orders",
        passive_deletes=True,
        lazy="selectin",
    )
    lines: Mapped[list[SaleOrderLine]] = relationship(
        back_populates="sale_order",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )


class SaleOrderLine(Base):
    __tablename__ = "sale_order_lines"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0", name="unit_price_non_negative"),
        CheckConstraint("subtotal >= 0", name="subtotal_non_negative"),
        UniqueConstraint("odoo_id", name="uq_sale_order_lines_odoo_id"),
        Index("ix_sale_order_lines_odoo_id", "odoo_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    odoo_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sale_order_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("sale_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    odoo_write_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    sale_order: Mapped[SaleOrder] = relationship(
        back_populates="lines",
        passive_deletes=True,
        lazy="selectin",
    )
    product: Mapped[Product] = relationship(
        back_populates="sale_order_lines",
        passive_deletes=True,
        lazy="selectin",
    )
