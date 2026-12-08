# Data dictionary and business rules

All source IDs are text. Dates use ISO `YYYY-MM-DD`. Currency is USD for the sample, stored as integer cents.

| Feed | Grain / primary key | Other fields |
|---|---|---|
| customers | One customer / customer_id | name, email, region, created_at |
| orders | One order / order_id | customer_id (FK), order_date, status, amount_cents |
| transactions | One payment record / transaction_id | order_id (FK), transaction_date, status, amount_cents |
| support | One support ticket / ticket_id | customer_id (FK), opened_at, status, category |

## Customer 360 output

| Column | Meaning |
|---|---|
| customer_id | Canonical identifier; unique in output |
| name, region, created_at | Customer attributes |
| completed_orders | Count of orders with completed status |
| sales_cents | Sum of completed order amounts |
| paid_cents | Sum of paid transactions linked to the customer's orders |
| last_order_date | Most recent completed order date; null if none |
| tickets | Count of support tickets, all statuses |
| open_tickets | Count of currently open tickets in the snapshot |
| segment | No purchases: 0 completed orders; Occasional buyer: 1–4; Repeat buyer: 5+ |

## Quality and limitations

Required fields, duplicate keys, date validity, allowed statuses, non-negative amounts and parent-key existence are checked. Rejections are stored with source filename, source line and reason, without raw personal data. The sample deliberately includes eight invalid or duplicate records. The email check is basic, not a deliverability check. Identity resolution across disconnected CRM identifiers, payment/order reconciliation at individual order level, refunds and customer consent management are not implemented. Email is excluded from the published Gold CSV, but retained in the local clean table for this fictitious dataset.
