-- =============================================================================
-- Zippto Night Owl - DuckDB Analytical Warehouse Schema
-- Note: Raw CSV files live in dataset/ (read-only). This schema documents
-- the tables built by src/cleaning.py inside data/processed/zippto.duckdb.
-- =============================================================================

-- Raw source tables (loaded unmodified for auditability)
--   raw_orders            : ~340,249 raw order/refund/cancel rows (mixed UTC/IST, dups, test)
--   customers             : 42,000 customer dimension rows
--   stores                : 28 dark stores (16 night-enabled, 12 day-only)
--   riders                : 240 riders (60 per city)
--   experiment_assignment : 42,000 randomized assignments (free_delivery vs control)
--   cost_rider_by_hour    : 24 hourly rider cost tiers (₹34 / ₹42 / ₹58)
--   cost_params           : single-row parameter table loaded from cost_sheet.json

-- Curated analytical tables (built after cleaning + IST normalization)
--   delivered_orders      : cleaned, deduplicated, non-test DELIVERED orders with linked refunds,
--                           experiment group, store flags, IST time features, and unit-cost allocations
--   refunds_clean         : deduplicated non-test REFUNDED rows linked via base_order_id
--   cancelled_orders      : deduplicated non-test CANCELLED orders (excluded from KPI denominators)
--   store_nights          : complete 16 stores x 56 launch nights = 896 row spine (includes 0-order nights)
--   cleaning_summary      : auditable before/after log of all data-quality issues

SELECT table_name, estimated_size
FROM duckdb_tables()
WHERE schema_name = 'main'
ORDER BY table_name;
