-- Cleaning pipeline (DuckDB). Each step is a separate table so row counts can be audited.
CREATE TABLE raw AS SELECT * FROM read_csv('data/raw/orders.csv.gz', header=true,
  types={'created_at':'VARCHAR','is_test':'BOOLEAN','promo_code':'VARCHAR'});
CREATE TABLE stores AS SELECT * FROM read_csv('data/raw/stores.csv');
CREATE TABLE experiment AS SELECT * FROM read_csv('data/raw/experiment_assignment.csv');
CREATE TABLE customers AS SELECT * FROM read_csv('data/raw/customers.csv');
CREATE TABLE rider_cost AS SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv');

-- 1. Timestamps: values ending in 'Z' (legacy_pos) are UTC, so add 5h30m. The rest are already IST.
-- 2. City: trim, lower-case, then map every alias to one name.
CREATE TABLE typed AS
SELECT * EXCLUDE (city, created_at),
  CASE WHEN created_at LIKE '%Z'
       THEN CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP) + INTERVAL '330 minutes'
       ELSE CAST(created_at AS TIMESTAMP) END AS ts_ist,
  CASE lower(trim(city))
       WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
       WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
       WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
       WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city
FROM raw;

-- 3. Duplicates: the same order_id + status is one order (often logged once by the app and once by the POS).
CREATE TABLE dedup AS
SELECT * FROM typed
QUALIFY row_number() OVER (PARTITION BY order_id, status ORDER BY source_system, ts_ist) = 1;

-- 4. Test orders out.
CREATE TABLE no_test AS SELECT * FROM dedup WHERE NOT is_test;

-- 5. Refunds are negative rows with id '<order_id>-R'. Attach them to the ORIGINAL order.
CREATE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund_amount
FROM no_test WHERE status='REFUNDED' GROUP BY 1;

-- 6. Final fact table: delivered orders only; day/night and launch flags use the order's own IST time.
CREATE TABLE orders AS
SELECT o.order_id, o.customer_id, o.store_id, o.city, o.ts_ist,
  hour(o.ts_ist) AS hr,
  hour(o.ts_ist) < 4 AS is_night,
  o.ts_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
  o.gmv, o.discount, o.delivery_fee, coalesce(r.refund_amount,0) AS refund_amount,
  o.promised_minutes, o.delivered_minutes,
  o.delivered_minutes <= o.promised_minutes AS on_time,
  coalesce(e.experiment_group,'unassigned') AS experiment_group
FROM no_test o
LEFT JOIN refunds r USING (order_id)
LEFT JOIN experiment e USING (customer_id)
WHERE o.status='DELIVERED';

-- 7. Night store cost: every night-enabled store x every night since launch (including empty ones).
CREATE TABLE store_nights AS
SELECT s.store_id, s.city, CAST(d.range AS DATE) AS night,
       (SELECT 2300.0) AS store_cost
FROM stores s, range(TIMESTAMP '2026-09-28', TIMESTAMP '2026-11-23', INTERVAL 1 DAY) d
WHERE s.night_enabled;

CREATE TABLE margin AS
WITH per_night AS (
  SELECT store_id, CAST(ts_ist AS DATE) AS night, count(*) AS n
  FROM orders WHERE is_night AND since_launch GROUP BY 1,2)
SELECT o.*,
  0.22*(o.gmv-o.discount) + o.delivery_fee AS net_revenue,
  r.rider_cost_per_order AS rider_cost,
  7.0::DOUBLE AS packaging_cost,
  CASE WHEN o.is_night AND o.since_launch THEN 2300.0/p.n ELSE 0 END AS store_cost,
  0.22*(o.gmv-o.discount) + o.delivery_fee - r.rider_cost_per_order - 7.0
    - CASE WHEN o.is_night AND o.since_launch THEN 2300.0/p.n ELSE 0 END AS cm
FROM orders o
JOIN rider_cost r ON r.hour=o.hr
LEFT JOIN per_night p ON p.store_id=o.store_id AND p.night=CAST(o.ts_ist AS DATE);
