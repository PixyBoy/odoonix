from odoo_sync.infrastructure.database.models.contact import Contact
from odoo_sync.infrastructure.database.models.product import Product
from odoo_sync.infrastructure.database.models.sale_order import SaleOrder, SaleOrderLine
from odoo_sync.infrastructure.database.models.sync_log import SyncLog
from odoo_sync.infrastructure.database.models.sync_run import SyncRun

__all__ = [
    "Contact",
    "Product",
    "SaleOrder",
    "SaleOrderLine",
    "SyncLog",
    "SyncRun",
]
