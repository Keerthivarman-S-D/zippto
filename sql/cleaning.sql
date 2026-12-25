-- =============================================================================
-- Zippto Night Owl - Auditable SQL Cleaning Transformation (DuckDB)
-- Demonstrates the exact SQL equivalent of src/cleaning.py directly over
-- raw_orders, verifying city normalization, UTC->IST conversion, deduplication,
-- test-order removal, and refund linking.
-- =============================================================================

-- 1. Standardize city labels and convert UTC ('legacy_pos', trailing 'Z') to IST
WITH normalized AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        rider_id,
        CASE LOWER(TRIM(city))
            WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'bangalore' THEN 'Bengaluru'
            WHEN 'blr' THEN 'Bengaluru'
            WHEN 'mumbai' THEN 'Mumbai'
            WHEN 'bombay' THEN 'Mumbai'
            WHEN 'gurugram' THEN 'Gurugram'
            WHEN 'gurgaon' THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad'
            WHEN 'hyd' THEN 'Hyderabad'
            ELSE NULL
        END AS city,
        CASE
            WHEN source_system = 'legacy_pos' THEN
                CAST(CAST(created_at AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata' AS TIMESTAMP)
            ELSE
                CAST(created_at AS TIMESTAMP)
        END AS created_at_ist,
        source_system,
        ENDS_WITH(created_at, 'Z') AS is_utc_raw,
        status,
        gmv,
        discount,
        delivery_fee,
        promo_code,
        promised_minutes,
        delivered_minutes,
        is_test,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END, created_at
        ) AS rn
    FROM raw_orders
),

-- 2. Deduplicate on order_id after normalization and remove QA test orders
dedup_nontest AS (
    SELECT *
    FROM normalized
    WHERE rn = 1
      AND NOT COALESCE(is_test, FALSE)
      AND customer_id NOT ILIKE '%TEST%'
),

-- 3. Aggregate refund rows by parent order_id (strip '-R' suffix)
refund_agg AS (
    SELECT
        REGEXP_REPLACE(order_id, '-R$', '') AS parent_order_id,
        SUM(-gmv) AS refund_amount,
        COUNT(*) AS refund_count
    FROM dedup_nontest
    WHERE status = 'REFUNDED'
    GROUP BY 1
)

SELECT
    COUNT(*) AS total_raw_rows,
    SUM(CASE WHEN ENDS_WITH(created_at, 'Z') THEN 1 ELSE 0 END) AS raw_utc_rows,
    (SELECT COUNT(*) FROM normalized WHERE rn > 1) AS duplicate_rows_removed,
    (SELECT COUNT(*) FROM normalized WHERE rn = 1 AND COALESCE(is_test, FALSE)) AS unique_test_rows_removed,
    (SELECT COUNT(*) FROM dedup_nontest WHERE status = 'DELIVERED') AS clean_delivered_orders,
    (SELECT COUNT(*) FROM dedup_nontest WHERE status = 'CANCELLED') AS clean_cancelled_orders,
    (SELECT COUNT(*) FROM dedup_nontest WHERE status = 'REFUNDED') AS clean_refund_rows,
    (SELECT COALESCE(SUM(refund_amount), 0) FROM refund_agg) AS total_refund_amount
FROM raw_orders;
