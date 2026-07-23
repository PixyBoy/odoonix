from odoo_sync.infrastructure.database.repositories.contact import SqlAlchemyContactRepository
from odoo_sync.infrastructure.database.repositories.product import SqlAlchemyProductRepository
from odoo_sync.infrastructure.database.repositories.sale_order import SqlAlchemySaleOrderRepository
from odoo_sync.infrastructure.database.repositories.sale_order_line import (
    SqlAlchemySaleOrderLineRepository,
)
from odoo_sync.infrastructure.database.repositories.sync_log import SqlAlchemySyncLogRepository
from odoo_sync.infrastructure.database.repositories.sync_run import SqlAlchemySyncRunRepository

__all__ = [
    "SqlAlchemyContactRepository",
    "SqlAlchemyProductRepository",
    "SqlAlchemySaleOrderLineRepository",
    "SqlAlchemySaleOrderRepository",
    "SqlAlchemySyncLogRepository",
    "SqlAlchemySyncRunRepository",
]
