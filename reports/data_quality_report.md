# Zippto Night Owl — Data Quality & Cleaning Audit Report

**Source Directory:** `dataset/` (strictly read-only; unmodified)  
**Processed Outputs:** `data/processed/` (`delivered_orders.parquet`, `refunds_clean.parquet`, `cancelled_orders.parquet`, `store_nights.parquet`, `cleaning_summary.csv`, `zippto.duckdb`)  
**Cleaning Pipeline:** [`src/cleaning.py`](../src/cleaning.py) and [`sql/cleaning.sql`](../sql/cleaning.sql)

---

## 1. Executive Reconciliation Summary

| Stage | Rows | Change | Notes |
|---|---:|---:|---|
| Raw `orders.csv` rows | **340,249** | — | 16 weeks (3 Aug – 22 Nov 2026) + 36 late refund rows on 23 Nov |
| Remove duplicate `order_id` rows | **336,547** | −3,702 | Post-normalization dedup (1,133 exact + 2,569 cross-system/spelling dups) |
| Remove QA / test orders (`is_test=True`, `C_TEST_QA`) | **335,647** | −900 | 870 `DELIVERED` + 30 `CANCELLED` (917 raw before dedup; 17 overlapped dups) |
| Separate `REFUNDED` adjustment rows | **325,642** | −10,005 | Negative rows linked to parent `order_id` via `-R` suffix strip |
| Exclude `CANCELLED` orders from fulfilled KPIs | **316,981** | −8,661 | Retained in `cancelled_orders` audit table |
| **Clean `DELIVERED` orders (16 weeks)** | **316,981** | — | **143,255 pre-launch (Wk 1–8) + 173,726 post-launch (Wk 9–16)** |

Post-launch breakdown (≥ `2026-09-28 00:00:00 IST`): **29,343 Night** (00:00–03:59 IST, 16.89%) + **144,383 Day** (06:00–23:59 IST, 83.11%) = **173,726 delivered orders**.

![Data Quality Waterfall](figures/08_data_cleaning_waterfall.png)

---

## 2. Detailed Data-Quality Issue Register

| ID | Issue | Rows Affected | Before | After | Cleaning Method | Business Impact |
|---|---|---:|---:|---:|---|---|
| DQ-01 | Duplicate order records (exact + cross-system) | 3,702 | 340,249 | 336,547 | Normalize city & UTC→IST *first*, then deduplicate on `order_id` keeping `app` row deterministically (0 attribute conflicts confirmed). | Prevents double-counting **3,477 `DELIVERED`**, **123 `REFUNDED`**, and **102 `CANCELLED`** rows (17 were test rows). Naive `drop_duplicates()` catches only **1,133** rows! |
| DQ-02 | Inconsistent city spellings, casing & whitespace | 102,359 | 13 labels | 4 cities | Trim, lowercase, map variants (`Bangalore`/`BLR`/`bengaluru ` → `Bengaluru`; `Bombay`/`mumbai` → `Mumbai`; `Gurgaon`/`gurugram` → `Gurugram`; `Hyd`/`hyderabad` → `Hyderabad`). | Prevents city GMV and margin fragmentation across 13 raw labels. |
| DQ-03 | Mixed UTC & IST timestamps (`legacy_pos` vs `app`) | 102,224 | 102,224 UTC | 0 UTC | Cross-checked 100% alignment between `source_system='legacy_pos'` and trailing `'Z'`. Converted UTC → `Asia/Kolkata` (+05:30). | Aligns all 335,647 non-test rows to IST prior to Night/Day bucketing and launch filtering. |
| DQ-04 | Midnight-window classification errors | 15,484 | 15,484 | 0 | Classify Night strictly as `hour_ist ∈ {0,1,2,3}` *after* UTC→IST conversion. | Without UTC conversion, **15,484 delivered orders** land in the wrong Night/Day window (and wrong ₹58 vs ₹34/₹42 rider cost tier!). |
| DQ-05 | Refunds as separate negative rows (+6h lag) | 10,005 | 10,005 separate | 0 unlinked | Strip `-R` suffix, validate 100% match to parent `DELIVERED` orders, aggregate `refund_amount = SUM(-gmv)`, and attribute refunds to **parent order time**. | Exact **+360 min (+6 h) lag** on every refund! Without parent linking, **4,303 refunds** cross Night/Day boundaries and **33 refunds** cross the launch cutoff. |
| DQ-06 | QA / test orders (`is_test=True`, `C_TEST_QA`) | 900 | 336,547 | 335,647 | Drop rows with `is_test=True` or `customer_id` containing `TEST` after deduplication. | Removes 870 fake `DELIVERED` and 30 `CANCELLED` rows (917 raw before dedup). |
| DQ-07 | Missing values (`promo_code`, `delivered_minutes`) | 299,820 | 18,921 null SLA | 0 null SLA (deliv.) | Preserve NULL `promo_code` as organic/no-promo. Confirm all 18,666 post-clean NULL `delivered_minutes` belong exclusively to `CANCELLED`/`REFUNDED`. | 100% of delivered orders have valid delivery-time measurements. |
| DQ-08 | Non-delivered / invalid statuses | 8,661 | 335,647 | 316,981 | Assert `status ∈ {DELIVERED, CANCELLED, REFUNDED}` (0 invalid); exclude `CANCELLED` from fulfilled KPIs. | Keeps SLA, AOV, and unit economics strictly on completed deliveries. |
| DQ-09 | Foreign-key & cross-table city integrity | 0 | 0 | 0 | Validate `customer_id`, `store_id`, `rider_id` against dimensions; assert city matches across all 3 tables; verify 42,000 experiment IDs match `customers.csv`. | Zero orphan orders, zero city mismatches, zero orders before customer `signup_date`. |
| DQ-10 | Invalid monetary values (sign/bound checks) | 0 | 0 | 0 | Assert positive GMV on non-refunds, negative GMV on refunds, non-negative discounts/fees, and `refund_amount ≤ parent_gmv`. | Refund ratio ranges 0.20–1.00 (mean 0.60); 66 full refunds, 9,939 partial refunds; zero over-refunds. |
| DQ-11 | Store-night fixed-cost spine (0-order check) | 0 | 896 spine | 896 spine | `CROSS JOIN` 16 night-enabled stores × 56 launch nights (`2026-09-28` to `2026-11-22`). | Avoids phantom 57th night caused by 36 late refund rows on `2026-11-23`. All 896 store-nights had ≥10 orders (min 10, max 66, mean 32.75). |

---

## 3. Raw Schema & Dimension Checks

- `orders.csv`: 340,249 rows × 15 columns (mixed `app` IST and `legacy_pos` UTC timestamps).
- `customers.csv`: 42,000 unique customers across 4 cities (`signup_date` range `2025-06-30` to `2026-08-03`).
- `stores.csv`: 28 dark stores (7 per city: 4 `night_enabled=True`, 3 `night_enabled=False`). Zero night orders occurred at non-night-enabled stores.
- `riders.csv`: 240 riders (60 per city).
- `experiment_assignment.csv`: 42,000 unique customers (`free_delivery`: 21,098; `control`: 20,902; all assigned `2026-09-28`).
- `cost_rider_by_hour.csv`: 24 rows (`₹58` for 00–03, `₹42` for 04–05 & 22–23, `₹34` for 06–21).
- `cost_sheet.json`: `gross_margin_on_goods = 0.22`, `packaging_cost_per_order = ₹7.00`, `night_store_cost_per_store_per_night_inr = ₹2,300.00`.

---

## 4. Audit Reproducibility

Every transformation is validated by **15 analytics `pytest` tests** (`tests/test_cleaning.py`, `tests/test_metrics.py`, `tests/test_reconciliation.py`) and **21 SQL-vs-Python reconciliation checks** (max absolute diff `< 0.005` on rounded SQL outputs, `0.0` exact on counts and Net GMV). Combined with 15 deployment/bootstrap tests in `tests/test_bootstrap.py`, the full test suite stands at **30/30 passing**.
