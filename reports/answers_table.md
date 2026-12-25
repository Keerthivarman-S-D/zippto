# Zippto Night Owl — Answers Table (Q1–Q12)

All answers use **cleaned, deduplicated, non-test `DELIVERED` orders** with timestamps converted to **IST (`Asia/Kolkata`)**.
- **Night:** `00:00:00 – 03:59:59 IST` (hours 0–3). **Day:** all other operating hours (6–23).
- **Since launch:** `created_at_ist >= '2026-09-28 00:00:00'` (Weeks 9–16, 56 nights).
- **Cost formula (`cost_sheet.json`):** `net_revenue = 0.22 × (gmv − discount) + delivery_fee`; `packaging = ₹7`; `rider_cost` from `cost_rider_by_hour.csv`; `night_store_cost = ₹2,300` × 16 night-enabled stores × 56 nights = `₹20,60,800`.
- **Reconciliation:** All 21 SQL vs Python checks **PASSED** ([`sql_python_reconciliation.csv`](../data/processed/sql_python_reconciliation.csv)). Full executable file: [`sql/business_questions.sql`](../sql/business_questions.sql).

---

## Summary Table

| # | Question | Verified Answer | Notes / Denominator |
|---|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **316,981** | 143,255 pre-launch + 173,726 post-launch |
| **Q2** | Net GMV (GMV − refunds) by city since launch, ranked | **#1 Bengaluru:** ₹32,123,771.74<br>**#2 Mumbai:** ₹29,164,027.49<br>**#3 Gurugram:** ₹17,017,372.66<br>**#4 Hyderabad:** ₹16,815,852.52 | Linked via parent `order_id` (`-R` strip); total ₹95,121,024.41 |
| **Q3** | Share of orders since launch that are night orders (%) | **16.89%** (29,343 / 173,726) | `16.8904%` exact |
| **Q4** | AOV (GMV) of night vs day orders since launch | **Night:** ₹475.08 \| **Day:** ₹575.30 | Night basket is ₹100.22 (−17.4%) smaller |
| **Q5** | On-time delivery % (night vs day since launch) | **Night:** 80.31% \| **Day:** 66.58% | Night promises **15 min** vs Day **10 min** (avg actual: 12.5m vs 9.1m) |
| **Q6** | Contribution margin / order (night vs day since launch) | **Night:** **−₹21.52** \| **Day:** **+₹97.17** | Includes full 896 store-night fixed cost spine (₹20.61 L) |
| **Q7** | City with most negative CM per night order | **Hyderabad (−₹52.14 / order)** | Gurugram close #2 (−₹50.65); Mumbai (−₹9.41); Bengaluru (−₹1.77) |
| **Q8** | Night repeat rate (≥2 night orders since launch) | **85.72%** (7,687 / 8,968) | Denominator = unique customers with ≥1 night order since launch |
| **Q9** | Refund rate (refunded GMV / GMV), night vs day | **Night:** 2.72% \| **Day:** 1.81% | Night refund rate is **1.50×** higher than Day |
| **Q10** | Duplicate order rows removed | **3,702** | 3,477 DELIVERED, 123 REFUNDED, 102 CANCELLED (17 overlapped test rows) |
| **Q11** | Raw rows with timestamps stamped in UTC | **102,224** | 100% align with `source_system='legacy_pos'` & trailing `'Z'` |
| **Q12** | Experiment: night orders/user (Free vs Control) & % lift | **Free:** 0.7467 \| **Control:** 0.6501 \| **Lift: +14.85%** | ITT over all 42,000 assigned users (21,098 vs 20,902); `p = 1.66e-10` |

---

## Executable DuckDB SQL Queries

### Q1 — Delivered orders after cleaning (all 16 weeks)
```sql
SELECT COUNT(*) AS delivered_orders
FROM delivered_orders;
```

### Q2 — Net GMV by city since launch, ranked
```sql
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
```

### Q3 — Share of orders since launch that are night orders (%)
```sql
SELECT
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*) AS total_orders_since_launch,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM delivered_orders
WHERE since_launch = TRUE;
```

### Q4 — Average order value (GMV) of night vs day orders since launch
```sql
SELECT
    period,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv,
    ROUND(AVG(gmv - refund_amount), 2) AS aov_net_gmv
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY period
ORDER BY period DESC;
```

### Q5 — On-time delivery % (night vs day since launch)
```sql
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
```

### Q6 — Contribution margin per order (night vs day since launch)
```sql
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
        (o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost
         - CASE WHEN o.period = 'Night' THEN s.total_fixed_store_cost ELSE 0.0 END) / o.orders, 2
    ) AS contribution_margin_per_order,
    ROUND(
        o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost
        - CASE WHEN o.period = 'Night' THEN s.total_fixed_store_cost ELSE 0.0 END, 2
    ) AS total_contribution_margin
FROM order_totals o
CROSS JOIN store_night_total s
ORDER BY o.period DESC;
```

### Q7 — City with most negative contribution margin per night order
```sql
WITH night_city_orders AS (
    SELECT city, COUNT(*) AS night_orders, SUM(net_revenue) AS total_net_revenue,
           SUM(rider_cost) AS total_rider_cost, SUM(packaging_cost) AS total_packaging_cost
    FROM delivered_orders
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY city
),
night_city_stores AS (
    SELECT city, COUNT(*) AS store_nights, SUM(fixed_store_night_cost) AS total_fixed_store_cost
    FROM store_nights
    GROUP BY city
)
SELECT
    o.city, o.night_orders, s.store_nights,
    ROUND(o.total_net_revenue / o.night_orders, 2) AS net_rev_per_order,
    ROUND(s.total_fixed_store_cost / o.night_orders, 2) AS store_cost_per_order,
    ROUND((o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - s.total_fixed_store_cost) / o.night_orders, 2) AS cm_per_night_order,
    ROUND(o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - s.total_fixed_store_cost, 2) AS total_night_cm
FROM night_city_orders o
JOIN night_city_stores s ON o.city = s.city
ORDER BY cm_per_night_order ASC;
```

### Q8 — Night repeat rate (≥2 night orders since launch)
```sql
WITH customer_night_counts AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered_orders
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM customer_night_counts;
```

### Q9 — Refund rate (refunded GMV / GMV), night vs day since launch
```sql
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
```

### Q10 — Duplicate order rows removed
```sql
WITH normalized AS (
    SELECT
        order_id,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END, created_at
        ) AS rn
    FROM raw_orders
)
SELECT COUNT(*) AS duplicate_rows_removed
FROM normalized
WHERE rn > 1;
```

### Q11 — Raw rows with timestamps stamped in UTC
```sql
SELECT COUNT(*) AS raw_utc_rows
FROM raw_orders
WHERE source_system = 'legacy_pos'
  AND ENDS_WITH(created_at, 'Z');
```

### Q12 — Experiment: night orders per assigned user & % lift
```sql
WITH assigned_night AS (
    SELECT ea.customer_id, ea.experiment_group, COUNT(d.order_id) AS night_orders
    FROM experiment_assignment ea
    LEFT JOIN delivered_orders d
        ON ea.customer_id = d.customer_id AND d.since_launch = TRUE AND d.is_night = TRUE
    GROUP BY ea.customer_id, ea.experiment_group
),
group_stats AS (
    SELECT experiment_group, COUNT(*) AS assigned_users,
           SUM(night_orders) AS total_night_orders,
           AVG(CAST(night_orders AS DOUBLE)) AS night_orders_per_user
    FROM assigned_night
    GROUP BY experiment_group
)
SELECT
    experiment_group, assigned_users, total_night_orders,
    ROUND(night_orders_per_user, 6) AS night_orders_per_user,
    ROUND(100.0 * (night_orders_per_user
        / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER () - 1.0), 4) AS pct_lift_vs_control
FROM group_stats
ORDER BY experiment_group DESC;
```
