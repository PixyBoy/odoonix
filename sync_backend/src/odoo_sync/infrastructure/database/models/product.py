from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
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
    from odoo_sync.infrastructure.database.models.sale_order import SaleOrderLine


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("sale_price >= 0", name="sale_price_non_negative"),
        UniqueConstraint("odoo_id", name="uq_products_odoo_id"),
        Index("ix_products_odoo_id", "odoo_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    odoo_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    internal_reference: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    sale_price: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    product_type: Mapped[str] = mapped_column(String(32), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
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

    sale_order_lines: Mapped[list[SaleOrderLine]] = relationship(
        back_populates="product",
        passive_deletes=True,
        lazy="selectin",
    )
