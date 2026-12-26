# AI Judgment, Verification & Self-Correction Log

This document transparently explains where AI assisted in the Zippto Night Owl project, what independent validation methods were applied, and **one genuine analytical error that was caught and corrected** before finalizing results.

---

## 1. Where AI Assisted

- **Pipeline architecture & boilerplate:** Structuring modular Python modules (`src/config.py`, `src/ingestion.py`, `src/cleaning.py`, `src/metrics.py`, `src/unit_economics.py`, `src/experiment.py`, `src/spillover.py`, `src/forecasting.py`), DuckDB SQL scripts (`sql/*.sql`), and the 8-page Streamlit BI dashboard (`dashboard/`).
- **Statistical & forecasting implementation:** Implementing Welch’s t-tests, chi-square proportion tests, vectorized percentile bootstrap 95% CIs (1,000 resamples), frequency-stratified DiD spillover checks, and time-based holdout evaluation across three forecasting models.
- **Reporting & visualization:** Drafting structured Markdown documentation, Matplotlib high-DPI report figures, ReportLab PDF layout, and executed Jupyter notebooks.

---

## 2. Independent Verification Methods

Every business figure was cross-checked through **multiple independent paths**:

1. **Dual-Engine Reconciliation (DuckDB SQL vs Pandas Python):** All 12 business questions (21 distinct numeric assertions including per-city Q2 Net GMV) were computed independently in DuckDB SQL (`sql/business_questions.sql`) and pure Pandas (`src/metrics.py`). All 21 checks passed (`sql_python_reconciliation.csv`, max diff `< 0.005` solely from `ROUND(..., 2)` in SQL; exact `0.0` on row counts and Net GMV).
2. **Automated `pytest` Suite (30 tests passing: 15 analytics + 15 deployment/bootstrap):**
   - `tests/test_cleaning.py`: raw file presence, unique `order_id`s across all status tables, zero test orders remaining, canonical 4 cities only, strict IST Night/Day partitioning, zero null `delivered_minutes` on delivered rows, exact refund sum reconciliation, zero over-refunds, and complete 896-row store-night spine.
   - `tests/test_metrics.py`: exact `cost_sheet.json` formula check row-by-row, full fixed-cost allocation check (`₹20,60,800`), 42,000 unique experiment users, and valid forecast interval ordering (`lower_95 ≤ forecast ≤ upper_95`).
   - `tests/test_reconciliation.py`: SQL vs Python pass flag, all 12 SQL queries execute non-empty, and Night/Day vs City vs Hourly totals reconcile identically.
   - `tests/test_bootstrap.py`: deployment-safe missing-file checks, cache fast path, `cost_params.json` fallback, zip-slip protection, `gdown` Google Drive URL parsing & download handling, HTML error detection, and malformed ZIP rejection.
3. **Referential & Boundary Checks:** Verified 0 orphan `customer_id`/`store_id`/`rider_id` keys, 0 cross-table city mismatches, 0 orders placed before customer `signup_date`, 0 night orders at `night_enabled=False` stores, and 100% alignment between `source_system='legacy_pos'` and trailing `'Z'` UTC suffix.
4. **Counterfactual & Sensitivity Checks:** Explicitly stress-tested refund accounting (`cost_sheet.json` primary vs lost 22% margin vs 100% full refund absorbed) and post-novelty Week 8 fee-restoration math rather than relying solely on the 8-week average.

---

## 3. A Real Mistake Caught and Corrected

### Initial Trap: Treating `max(created_at_ist)` Across All Non-Test Rows as the Launch End Date (Phantom 57th Night)

- **What happened initially:** During the first exploratory audit script, the dataset end date was computed from `df_nt['created_at_ist'].max().normalize()`, which returned **`2026-11-23`** (specifically `2026-11-23 05:03:47`). That initially produced **57 nights** (`2026-09-28` through `2026-11-23`) × **16 night-enabled stores** = **912 store-nights** — showing **896 active store-nights** and what *appeared* to be **16 zero-order store-nights** (`₹36,800` extra fixed cost!).
- **How it was discovered:** While cross-checking the dataset design ("16 weeks from 3 August 2026" = `16 × 7 = 112` days, ending **`2026-11-22`**), I inspected the rows dated `2026-11-23` directly instead of blindly trusting the summary count.
- **Root cause:** **All 36 rows on `2026-11-23` were `REFUNDED` adjustment rows** carrying an **exact +360-minute (+6-hour) timestamp lag** from evening orders delivered on `2026-11-22`!
  - Even bigger consequence uncovered by the same check: **4,303 refunds** shifted across Night/Day boundaries (e.g., 00:00–03:59 night orders refunded at 06:00–09:59 morning!) and **33 refunds** shifted across the `2026-09-28` launch cutoff.
- **Correction applied:**
  1. Anchored the calendar spine strictly to **16 full weeks (`2026-08-03` to `2026-11-22`)**, giving **56 launch nights × 16 stores = 896 store-nights** (`0` zero-order nights, exact fixed cost `₹20,60,800`, preventing a `₹36,800` overcount).
  2. Linked every `REFUNDED` row to its parent `DELIVERED` order via `base_order_id = REGEXP_REPLACE(order_id, '-R$', '')` so refunds inherit the **parent order’s** IST timestamp, Night/Day classification, and launch-window status.

### Secondary Catch During Cleaning Design
Early inspection also revealed `exact_dups = 1,133` vs `dup order_id = 3,702`. Had deduplication been executed *before* normalizing city spellings and converting UTC→IST, **2,569 cross-system / spelling duplicates** would have survived and inflated orders, GMV, and experiment lift! Our pipeline enforces normalization and timezone conversion *strictly prior* to deduplication and asserts zero conflicting attributes across duplicate `order_id`s.

---

## 4. Analytical Honesty & Limitations

- **Experiment balance nuance:** Account tenure (`signup_days_before_launch`) had `p = 0.0088` (`253.6` vs `256.6` days, ~1.1% difference). Rather than suppressing it, we report it transparently alongside the 5 balanced checks (`p ≥ 0.34`).
- **Fixed-cost allocation caveat:** Order-level CM in the experiment table reflects `night_store_cost` spread across actual store-night volume (both arms combined). If free delivery is stopped, store-night volume holds near Week 8 levels (since lift collapsed to −0.03%), which is why our counterfactual uses **Week 8 post-novelty behavior** rather than assuming the 8-week +14.85% lift persists.
