-- SQLite. Load the input tables with run_analysis.py, then run this setup.
CREATE TEMP TABLE observation_window AS
SELECT '2026-08-03 00:00:00' AS starts_ist,
       '2026-09-28 00:00:00' AS launch_ist,
       '2026-11-23 00:00:00' AS ends_ist;

CREATE TEMP VIEW normalized_orders AS
WITH city_keys AS (
    SELECT o.rowid AS source_row, o.*,
           CASE LOWER(TRIM(o.city))
               WHEN 'blr' THEN 'bengaluru'
               WHEN 'bangalore' THEN 'bengaluru'
               WHEN 'bombay' THEN 'mumbai'
               WHEN 'gurgaon' THEN 'gurugram'
               WHEN 'hyd' THEN 'hyderabad'
               ELSE LOWER(TRIM(o.city))
           END AS city_key
    FROM raw_orders AS o
)
SELECT o.source_row, o.order_id, o.customer_id, o.store_id, o.rider_id,
       CASE WHEN o.city_key = LOWER(s.city) THEN s.city END AS city,
       o.city AS raw_city, o.source_system, DATETIME(o.created_at) AS unshifted_time,
       CASE WHEN SUBSTR(o.created_at, -1) = 'Z'
            THEN DATETIME(o.created_at, '+330 minutes')
            ELSE DATETIME(o.created_at)
       END AS placed_ist,
       o.status, CAST(o.gmv AS REAL) AS gmv,
       CAST(o.discount AS REAL) AS discount,
       CAST(o.delivery_fee AS REAL) AS delivery_fee, o.promo_code,
       CAST(NULLIF(o.promised_minutes, '') AS REAL) AS promised_minutes,
       CAST(NULLIF(o.delivered_minutes, '') AS REAL) AS delivered_minutes,
       o.is_test = 'True' AS is_test
FROM city_keys AS o
LEFT JOIN stores AS s USING (store_id);

CREATE TEMP TABLE canonical_orders AS
SELECT DISTINCT order_id, customer_id, store_id, rider_id, city, placed_ist,
       status, gmv, discount, delivery_fee, promo_code,
       promised_minutes, delivered_minutes, is_test
FROM normalized_orders;

CREATE INDEX canonical_order_id ON canonical_orders(order_id);

CREATE TEMP TABLE delivered_orders AS
WITH refunds AS (
    SELECT SUBSTR(order_id, 1, LENGTH(order_id) - 2) AS original_order_id,
           -SUM(gmv) AS refunded_gmv
    FROM canonical_orders
    WHERE status = 'REFUNDED' AND is_test = 0
    GROUP BY original_order_id
)
SELECT o.*, COALESCE(r.refunded_gmv, 0) AS refunded_gmv,
       CAST(STRFTIME('%H', o.placed_ist) AS INTEGER) AS ist_hour,
       CASE WHEN TIME(o.placed_ist) < '04:00:00' THEN 'Night' ELSE 'Day' END AS hour_band
FROM canonical_orders AS o
LEFT JOIN refunds AS r ON r.original_order_id = o.order_id
WHERE o.status = 'DELIVERED' AND o.is_test = 0;

CREATE UNIQUE INDEX delivered_order_id ON delivered_orders(order_id);

CREATE TEMP TABLE launch_orders AS
SELECT o.*
FROM delivered_orders AS o CROSS JOIN observation_window AS w
WHERE o.placed_ist >= w.launch_ist AND o.placed_ist < w.ends_ist;

CREATE INDEX launch_customer_band ON launch_orders(customer_id, hour_band);

CREATE TEMP TABLE night_store_costs AS
WITH RECURSIVE nights(night_date) AS (
    SELECT DATE(launch_ist) FROM observation_window
    UNION ALL
    SELECT DATE(night_date, '+1 day') FROM nights CROSS JOIN observation_window
    WHERE DATE(night_date, '+1 day') < DATE(ends_ist)
), night_orders_by_store_date AS (
    SELECT store_id, DATE(placed_ist) AS night_date, COUNT(*) AS night_orders
    FROM launch_orders
    WHERE hour_band = 'Night'
    GROUP BY store_id, DATE(placed_ist)
)
SELECT s.store_id, s.city, n.night_date, COALESCE(o.night_orders, 0) AS night_orders,
       c.night_store_cost_per_store_per_night_inr AS store_cost
FROM stores AS s CROSS JOIN nights AS n CROSS JOIN cost_sheet AS c
LEFT JOIN night_orders_by_store_date AS o
    ON o.store_id = s.store_id AND o.night_date = n.night_date
WHERE s.night_enabled = 'True';

CREATE TEMP VIEW order_economics AS
SELECT o.order_id, o.city, o.hour_band,
       c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
       h.rider_cost_per_order AS rider_cost,
       c.packaging_cost_per_order AS packaging_cost
FROM launch_orders AS o CROSS JOIN cost_sheet AS c
LEFT JOIN rider_cost_by_hour AS h ON h.hour = o.ist_hour;

CREATE TEMP VIEW margin_ledger AS
SELECT city, hour_band, 1 AS order_count,
       net_revenue - rider_cost - packaging_cost AS contribution_margin
FROM order_economics
UNION ALL
SELECT city, 'Night', 0, -store_cost
FROM night_store_costs;

-- Q1. Delivered orders across all 16 weeks
SELECT COUNT(*) AS delivered_orders
FROM delivered_orders;

-- Q2. Net GMV and city rank since launch
WITH city_gmv AS (
    SELECT city, SUM(gmv - refunded_gmv) AS net_gmv
    FROM launch_orders
    GROUP BY city
)
SELECT RANK() OVER (ORDER BY net_gmv DESC) AS city_rank,
       city, ROUND(net_gmv, 2) AS net_gmv_inr
FROM city_gmv
ORDER BY city_rank, city;

-- Q3. Night share of delivered orders since launch
SELECT SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) AS night_orders, COUNT(*) AS total_orders,
       ROUND(100.0 * SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_pct
FROM launch_orders;

-- Q4. Average gross order value since launch
SELECT hour_band, ROUND(AVG(gmv), 2) AS aov_inr
FROM launch_orders
GROUP BY hour_band
ORDER BY hour_band DESC;

-- Q5. On-time delivery since launch
SELECT hour_band, SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
       COUNT(*) AS delivered_orders,
       ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct
FROM launch_orders
GROUP BY hour_band
ORDER BY hour_band DESC;

-- Q6. Contribution margin per order since launch
SELECT hour_band, SUM(order_count) AS delivered_orders,
       ROUND(SUM(contribution_margin), 2) AS contribution_margin_inr,
       ROUND(SUM(contribution_margin) / SUM(order_count), 2) AS margin_per_order_inr
FROM margin_ledger
GROUP BY hour_band
ORDER BY hour_band DESC;

-- Q7. City with the lowest night contribution margin per order
WITH city_margin AS (
    SELECT city, SUM(contribution_margin) / SUM(order_count) AS margin_per_order
    FROM margin_ledger
    WHERE hour_band = 'Night'
    GROUP BY city
    HAVING SUM(order_count) > 0
)
SELECT city, ROUND(margin_per_order, 2) AS margin_per_night_order_inr
FROM city_margin
WHERE margin_per_order = (SELECT MIN(margin_per_order) FROM city_margin)
ORDER BY city;

-- Q8. Night repeat rate since launch
WITH per_customer AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM launch_orders
    WHERE hour_band = 'Night'
    GROUP BY customer_id
)
SELECT SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers, COUNT(*) AS night_customers,
       ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_pct
FROM per_customer;

-- Q9. Refunded GMV as a share of gross GMV
SELECT hour_band, ROUND(SUM(refunded_gmv), 2) AS refunded_gmv_inr,
       ROUND(SUM(gmv), 2) AS gross_gmv_inr,
       ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) AS refund_pct
FROM launch_orders
GROUP BY hour_band
ORDER BY hour_band DESC;

-- Q10. Duplicate rows removed across all source statuses
SELECT (SELECT COUNT(*) FROM raw_orders)
       - (SELECT COUNT(*) FROM canonical_orders) AS duplicate_rows_removed;

-- Q11. Raw rows with UTC-stamped timestamps
SELECT COUNT(*) AS utc_rows
FROM raw_orders
WHERE created_at LIKE '%Z';

-- Q12. Night orders per assigned user and relative lift versus control
WITH by_group AS (
    SELECT a.experiment_group, COUNT(DISTINCT a.customer_id) AS assigned_users,
           COUNT(o.order_id) AS night_orders,
           1.0 * COUNT(o.order_id) / COUNT(DISTINCT a.customer_id) AS night_orders_per_user
    FROM experiment_assignment AS a
    LEFT JOIN launch_orders AS o ON o.customer_id = a.customer_id
        AND o.hour_band = 'Night' AND o.placed_ist >= a.assigned_at
    GROUP BY a.experiment_group
)
SELECT experiment_group, assigned_users, night_orders,
       ROUND(night_orders_per_user, 6) AS night_orders_per_user,
       CASE WHEN experiment_group = 'free_delivery' THEN ROUND(100.0 * (
           night_orders_per_user / (SELECT night_orders_per_user FROM by_group
                                    WHERE experiment_group = 'control') - 1), 2)
       END AS lift_vs_control_pct
FROM by_group
ORDER BY experiment_group DESC;
