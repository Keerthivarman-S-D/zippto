-- =============================================================================
-- Zippto Night Owl - Unit Economics SQL Analysis (DuckDB)
-- Computes hourly, city, and Night vs Day profitability including the complete
-- store-night fixed-cost spine (even zero-order store-nights).
-- =============================================================================

-- Hourly profitability since launch (cost_sheet.json formula + store-night cost spread over night hours)
WITH hourly_orders AS (
    SELECT
        hour_ist,
        period,
        COUNT(*) AS orders,
        SUM(gmv) AS gross_gmv,
        SUM(refund_amount) AS refunds,
        SUM(discount) AS discounts,
        SUM(delivery_fee) AS delivery_fees,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(night_store_cost) AS night_store_cost,
        SUM(contribution_margin) AS contribution_margin
    FROM delivered_orders
    WHERE since_launch = TRUE
    GROUP BY hour_ist, period
)
SELECT
    hour_ist,
    period,
    orders,
    ROUND(gross_gmv / orders, 2) AS aov_gmv,
    ROUND(net_revenue / orders, 2) AS net_rev_per_order,
    ROUND(rider_cost / orders, 2) AS rider_cost_per_order,
    ROUND(packaging_cost / orders, 2) AS pkg_cost_per_order,
    ROUND(night_store_cost / orders, 2) AS store_cost_per_order,
    ROUND(contribution_margin / orders, 2) AS cm_per_order,
    ROUND(contribution_margin, 2) AS total_cm
FROM hourly_orders
ORDER BY hour_ist;

-- City x Period profitability with full store-night spine check
WITH city_orders AS (
    SELECT
        city,
        period,
        COUNT(*) AS orders,
        SUM(gmv) AS gross_gmv,
        SUM(refund_amount) AS refunds,
        SUM(discount) AS discounts,
        SUM(delivery_fee) AS delivery_fees,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM delivered_orders
    WHERE since_launch = TRUE
    GROUP BY city, period
),
city_store_nights AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        SUM(CASE WHEN is_zero_order_night THEN 1 ELSE 0 END) AS zero_order_nights,
        SUM(fixed_store_night_cost) AS total_store_night_cost
    FROM store_nights
    GROUP BY city
)
SELECT
    c.city,
    c.period,
    c.orders,
    CASE WHEN c.period = 'Night' THEN s.store_nights ELSE 0 END AS store_nights,
    CASE WHEN c.period = 'Night' THEN s.zero_order_nights ELSE 0 END AS zero_order_nights,
    ROUND(c.net_revenue, 2) AS total_net_revenue,
    ROUND(c.rider_cost, 2) AS total_rider_cost,
    ROUND(c.packaging_cost, 2) AS total_packaging_cost,
    ROUND(CASE WHEN c.period = 'Night' THEN s.total_store_night_cost ELSE 0.0 END, 2) AS total_store_night_cost,
    ROUND(
        c.net_revenue - c.rider_cost - c.packaging_cost
        - CASE WHEN c.period = 'Night' THEN s.total_store_night_cost ELSE 0.0 END,
        2
    ) AS total_cm,
    ROUND(
        (c.net_revenue - c.rider_cost - c.packaging_cost
        - CASE WHEN c.period = 'Night' THEN s.total_store_night_cost ELSE 0.0 END) / c.orders,
        2
    ) AS cm_per_order
FROM city_orders c
LEFT JOIN city_store_nights s ON c.city = s.city
ORDER BY c.period DESC, cm_per_order ASC;
