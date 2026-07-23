# Odoo Adapter

The backend uses standard Odoo 17 XML-RPC endpoints:

- `/xmlrpc/2/common`
- `/xmlrpc/2/object`

No custom Odoo controllers, Odoo database access, or third-party Odoo SDK is used.

```mermaid
flowchart TD
    app["Sync Application"] --> port["ERPReader Port"]
    port --> adapter["OdooERPAdapter"]
    adapter --> client["OdooXmlRpcClient"]
    adapter --> mappers["Odoo Mappers"]
    mappers --> contracts["Internal Contracts"]
```

## Responsibilities

`ERPReader` is the application boundary. It exposes connection checks and page reads for
contacts, products, sale orders, and sale order lines. It returns only internal
immutable contracts and `Page` values.

`OdooERPAdapter` builds domains, requests exact fields, enforces `id asc` ordering,
applies keyset pagination, and maps raw records.

`OdooXmlRpcClient` handles authentication, timeout-aware XML-RPC calls, bounded retry,
and safe exception translation.

## Models and Fields

- `res.partner`: `id`, `name`, `email`, `phone`, `mobile`, `active`, `write_date`
- `product.product`: `id`, `name`, `default_code`, `list_price`, `detailed_type`,
  `active`, `write_date`
- `sale.order`: `id`, `name`, `partner_id`, `date_order`, `state`, `amount_total`,
  `write_date`
- `sale.order.line`: `id`, `order_id`, `product_id`, `product_uom_qty`, `price_unit`,
  `price_subtotal`, `write_date`

## Mapping Rules

Odoo `False` values become `None` only for optional strings and optional datetimes.
Required names, related fields, IDs, and numeric values reject `False`.

Many2one values must be non-empty lists or tuples whose first item is a positive integer
ID. Boolean IDs, zero, negative IDs, and unsupported shapes are mapping errors.

Odoo datetime strings are treated as UTC in `YYYY-MM-DD HH:MM:SS` format. Timezone-aware
`datetime` values are normalized to UTC. Naive datetimes are rejected.

Numeric values are converted with `Decimal(str(value))`. Booleans, invalid strings,
`NaN`, and infinities are rejected.

## Pagination and Windows

Reads use keyset pagination only:

- `id > after_id`
- `order: id asc`
- `limit: page_size + 1`

The lookahead row determines `has_more` and is not returned.

Incremental filters are caller-supplied:

- `write_date > updated_after`
- `write_date <= updated_until`

The adapter does not calculate watermarks, persist cursors, or create sync run records.

## Retry and Security

Retry is bounded exponential backoff through Tenacity. It applies only to temporary
transport failures such as connection resets, socket timeouts, and HTTP 502/503/504.
Authentication, authorization, mapping, validation, business faults, and HTTP
400/401/403/404 are not retried.

Passwords stay inside `Settings` and the XML-RPC client. Exceptions and logs use
sanitized metadata only.

## Current Exclusions

This adapter does not write to the Sync database, upsert records, create `sync_runs` or
`sync_logs`, manage cursors, run full or incremental sync orchestration, or expose HTTP
endpoints.
