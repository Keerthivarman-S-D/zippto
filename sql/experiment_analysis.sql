-- =============================================================================
-- Zippto Night Owl - Intention-to-Treat (ITT) Experiment SQL
-- Free-delivery vs control group across all 42,000 assigned users.
-- =============================================================================

WITH user_night AS (
    SELECT
        ea.customer_id,
        ea.experiment_group,
        c.city,
        COUNT(d.order_id) AS night_orders,
        SUM(CASE WHEN d.order_id IS NOT NULL THEN 1 ELSE 0 END) > 0 AS converted_night,
        COALESCE(SUM(d.gmv), 0.0) AS night_gmv,
        COALESCE(SUM(d.net_revenue), 0.0) AS night_net_revenue,
        COALESCE(SUM(d.delivery_fee), 0.0) AS night_delivery_fee,
        COALESCE(SUM(d.rider_cost), 0.0) AS night_rider_cost,
        COALESCE(SUM(d.packaging_cost), 0.0) AS night_packaging_cost,
        COALESCE(SUM(d.night_store_cost), 0.0) AS night_store_cost,
        COALESCE(SUM(d.contribution_margin), 0.0) AS night_cm
    FROM experiment_assignment ea
    JOIN customers c ON ea.customer_id = c.customer_id
    LEFT JOIN delivered_orders d
        ON ea.customer_id = d.customer_id
       AND d.since_launch = TRUE
       AND d.is_night = TRUE
    GROUP BY ea.customer_id, ea.experiment_group, c.city
)
SELECT
    experiment_group,
    COUNT(*) AS assigned_users,
    SUM(CASE WHEN converted_night THEN 1 ELSE 0 END) AS converters,
    ROUND(100.0 * AVG(CASE WHEN converted_night THEN 1.0 ELSE 0.0 END), 4) AS conversion_rate_pct,
    SUM(night_orders) AS total_night_orders,
    ROUND(AVG(CAST(night_orders AS DOUBLE)), 6) AS night_orders_per_user,
    ROUND(AVG(CASE WHEN night_orders > 0 THEN CAST(night_orders AS DOUBLE) END), 4) AS orders_per_buyer,
    ROUND(SUM(night_gmv) / NULLIF(SUM(night_orders), 0), 2) AS aov_gmv,
    ROUND(AVG(night_cm), 4) AS cm_per_assigned_user,
    ROUND(SUM(night_cm) / NULLIF(SUM(night_orders), 0), 2) AS cm_per_night_order,
    ROUND(SUM(night_cm), 2) AS total_night_cm
FROM user_night
GROUP BY experiment_group
ORDER BY experiment_group DESC;

-- Weekly novelty effect (launch weeks 1..8 = overall weeks 9..16)
WITH weeks AS (
    SELECT DISTINCT launch_week_num, week_num, week_start
    FROM delivered_orders
    WHERE since_launch = TRUE
),
user_week AS (
    SELECT
        ea.customer_id,
        ea.experiment_group,
        w.launch_week_num,
        COUNT(d.order_id) AS night_orders,
        COALESCE(SUM(d.contribution_margin), 0.0) AS night_cm
    FROM experiment_assignment ea
    CROSS JOIN weeks w
    LEFT JOIN delivered_orders d
        ON ea.customer_id = d.customer_id
       AND d.launch_week_num = w.launch_week_num
       AND d.is_night = TRUE
    GROUP BY ea.customer_id, ea.experiment_group, w.launch_week_num
)
SELECT
    launch_week_num,
    experiment_group,
    COUNT(*) AS assigned_users,
    SUM(night_orders) AS night_orders,
    ROUND(AVG(CAST(night_orders AS DOUBLE)), 6) AS night_orders_per_user,
    ROUND(100.0 * AVG(CASE WHEN night_orders > 0 THEN 1.0 ELSE 0.0 END), 4) AS weekly_conversion_pct,
    ROUND(AVG(night_cm), 4) AS cm_per_user
FROM user_week
GROUP BY launch_week_num, experiment_group
ORDER BY launch_week_num, experiment_group DESC;
