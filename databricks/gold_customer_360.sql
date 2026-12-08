-- Optional target-cloud example: requires validated Silver tables.
-- Not executed as part of the local tests.
CREATE SCHEMA IF NOT EXISTS gold;
CREATE OR REPLACE TABLE gold.customer_360 USING DELTA AS
WITH orders_agg AS (
    SELECT customer_id, COUNT(*) AS completed_orders,
           SUM(amount_cents) AS sales_cents, MAX(order_date) AS last_order_date
    FROM silver.orders WHERE status = 'completed' GROUP BY customer_id
), payments_agg AS (
    SELECT o.customer_id, SUM(t.amount_cents) AS paid_cents
    FROM silver.transactions t JOIN silver.orders o ON t.order_id = o.order_id
    WHERE t.status = 'paid' GROUP BY o.customer_id
), support_agg AS (
    SELECT customer_id, COUNT(*) AS tickets,
           SUM(CASE WHEN status = 'open' THEN 1 ELSE 0 END) AS open_tickets
    FROM silver.support GROUP BY customer_id
)
SELECT c.customer_id, c.name, c.region, c.created_at,
       COALESCE(o.completed_orders, 0) AS completed_orders,
       COALESCE(o.sales_cents, 0) AS sales_cents,
       COALESCE(p.paid_cents, 0) AS paid_cents,
       o.last_order_date,
       COALESCE(s.tickets, 0) AS tickets,
       COALESCE(s.open_tickets, 0) AS open_tickets,
       CASE WHEN COALESCE(o.completed_orders, 0) = 0 THEN 'No purchases'
            WHEN o.completed_orders >= 5 THEN 'Repeat buyer'
            ELSE 'Occasional buyer' END AS segment
FROM silver.customers c
LEFT JOIN orders_agg o USING (customer_id)
LEFT JOIN payments_agg p USING (customer_id)
LEFT JOIN support_agg s USING (customer_id);
