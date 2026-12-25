-- =============================================================================
-- Zippto Night Owl - All 12 Business Questions (DuckDB SQL)
-- Each statement is delimited by `-- @Q<N>` so src/metrics.py executes them
-- directly against data/processed/zippto.duckdb and cross-checks vs Python.
-- =============================================================================

-- @Q1: Delivered orders remaining after cleaning (all 16 weeks)
SELECT
    COUNT(*) AS delivered_orders
FROM delivered_orders;

-- @Q2: Net GMV (GMV minus refunds) by city since launch, ranked
SELECT
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS refunds,
    ROUND(SUM(gmv - refund_amount), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY city
ORDER BY net_gmv DESC;

-- @Q3: Share of orders since launch that are night orders (%)
SELECT
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*) AS total_orders_since_launch,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM delivered_orders
WHERE since_launch = TRUE;

-- @Q4: Average order value (GMV) of night vs day orders since launch
SELECT
    period,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv,
    ROUND(AVG(gmv - refund_amount), 2) AS aov_net_gmv
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY period
ORDER BY period DESC;

-- @Q5: On-time delivery % (delivered_minutes <= promised_minutes) night vs day since launch
SELECT
    period,
    COUNT(*) AS orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 4) AS on_time_pct,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY period
ORDER BY period DESC;

-- @Q6: Contribution margin per order night vs day since launch (incl. full store-night spine)
WITH order_totals AS (
    SELECT
        period,
        COUNT(*) AS orders,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost
    FROM delivered_orders
    WHERE since_launch = TRUE
    GROUP BY period
),
store_night_total AS (
    SELECT SUM(fixed_store_night_cost) AS total_fixed_store_cost
    FROM store_nights
)
SELECT
    o.period,
    o.orders,
    ROUND(o.total_net_revenue / o.orders, 2) AS net_revenue_per_order,
    ROUND(o.total_rider_cost / o.orders, 2) AS rider_cost_per_order,
    ROUND(o.total_packaging_cost / o.orders, 2) AS packaging_cost_per_order,
    ROUND(CASE WHEN o.period = 'Night' THEN s.total_fixed_store_cost / o.orders ELSE 0.0 END, 2) AS night_store_cost_per_order,
    ROUND(
        (
            o.total_net_revenue
            - o.total_rider_cost
            - o.total_packaging_cost
            - CASE WHEN o.period = 'Night' THEN s.total_fixed_store_cost ELSE 0.0 END
        ) / o.orders,
        2
    ) AS contribution_margin_per_order,
    ROUND(
        o.total_net_revenue
        - o.total_rider_cost
        - o.total_packaging_cost
        - CASE WHEN o.period = 'Night' THEN s.total_fixed_store_cost ELSE 0.0 END,
        2
    ) AS total_contribution_margin
FROM order_totals o
CROSS JOIN store_night_total s
ORDER BY o.period DESC;

-- @Q7: City with the most negative contribution margin per night order since launch
WITH night_city_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost
    FROM delivered_orders
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY city
),
night_city_stores AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        SUM(fixed_store_night_cost) AS total_fixed_store_cost
    FROM store_nights
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    s.store_nights,
    ROUND(o.total_net_revenue / o.night_orders, 2) AS net_rev_per_order,
    ROUND(s.total_fixed_store_cost / o.night_orders, 2) AS store_cost_per_order,
    ROUND(
        (o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - s.total_fixed_store_cost) / o.night_orders,
        2
    ) AS cm_per_night_order,
    ROUND(
        o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - s.total_fixed_store_cost,
        2
    ) AS total_night_cm
FROM night_city_orders o
JOIN night_city_stores s ON o.city = s.city
ORDER BY cm_per_night_order ASC;

-- @Q8: Night repeat rate (% of night customers with >= 2 night orders since launch)
WITH customer_night_counts AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM delivered_orders
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM customer_night_counts;

-- @Q9: Refund rate (refunded GMV / GMV) night vs day since launch
SELECT
    period,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 4) AS refund_rate_pct
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY period
ORDER BY period DESC;

-- @Q10: Number of duplicate order rows removed during cleaning
WITH normalized AS (
    SELECT
        order_id,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END, created_at
        ) AS rn
    FROM raw_orders
)
SELECT
    COUNT(*) AS duplicate_rows_removed
FROM normalized
WHERE rn > 1;

-- @Q11: Number of raw rows with timestamps stamped in UTC
SELECT
    COUNT(*) AS raw_utc_rows
FROM raw_orders
WHERE source_system = 'legacy_pos'
  AND ENDS_WITH(created_at, 'Z');

-- @Q12: Experiment: night orders per assigned user (free_delivery vs control) and % lift
WITH assigned_night AS (
    SELECT
        ea.customer_id,
        ea.experiment_group,
        COUNT(d.order_id) AS night_orders
    FROM experiment_assignment ea
    LEFT JOIN delivered_orders d
        ON ea.customer_id = d.customer_id
       AND d.since_launch = TRUE
       AND d.is_night = TRUE
    GROUP BY ea.customer_id, ea.experiment_group
),
group_stats AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(CAST(night_orders AS DOUBLE)) AS night_orders_per_user
    FROM assigned_night
    GROUP BY experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(night_orders_per_user, 6) AS night_orders_per_user,
    ROUND(
        100.0 * (
            night_orders_per_user
            / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER ()
            - 1.0
        ),
        4
    ) AS pct_lift_vs_control
FROM group_stats
ORDER BY experiment_group DESC;
