# Proposed Azure deployment

This document describes a target architecture rather than deployed infrastructure. The local implementation is the verified reference for transformations and data quality.

| Layer | Proposed service | Responsibility |
|---|---|---|
| Ingestion | Azure Data Factory | Scheduled copies from CRM, sales, billing and support sources |
| Bronze | ADLS Gen2 / Delta | Immutable source batches with ingestion timestamps |
| Silver | Azure Databricks / PySpark | Explicit schemas, normalization, referential checks, quarantine, deduplication |
| Gold | Databricks SQL / Delta | One customer row and pre-aggregated business measures |
| BI | Power BI | Customer segments, sales, payments, support metrics |

## Implementation sequence

1. Provision storage and a Databricks workspace; use managed identities and least-privilege roles, not embedded account keys.
2. Configure an ADF pipeline to land the four feeds in separate Bronze paths. Record batch IDs and load status. Start with full snapshots; introduce per-source watermarks only after defining late-arrival behavior.
3. Port the local validation logic to Spark with explicit schemas. Separate invalid rows and record quality counts per batch. Write validated tables to Silver Delta storage. Define deterministic duplicate ordering using source modification timestamps.
4. Run `databricks/gold_customer_360.sql` after the four Silver tables exist. Replace its example schema names if needed. Reconcile counts, sales, paid amounts and ticket totals against Silver tables.
5. Connect Power BI to the Gold table with a Databricks SQL warehouse. A simple report uses customer ID as grain and a single Gold table; do not join raw activity tables directly.

## Suggested Power BI measures (not executed)

```dax
Customers = DISTINCTCOUNT(customer_360[customer_id])
Buyers = CALCULATE([Customers], customer_360[completed_orders] > 0)
Sales USD = DIVIDE(SUM(customer_360[sales_cents]), 100)
Payments USD = DIVIDE(SUM(customer_360[paid_cents]), 100)
Open Tickets = SUM(customer_360[open_tickets])
```

Use segment and region as slicers. For time-series reporting, publish separate order and payment facts with a calendar dimension instead of deriving historical trends from a customer snapshot.

## Production controls

Restrict access to identity fields, encrypt storage, configure auditing and retention, and set alert thresholds for failed runs and rejected rows. Validate reconciliation and test incremental replays before release. Use a development subscription with a budget and remove unused compute resources.
