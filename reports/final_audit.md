# Zippto Night Owl — Independent Final Audit Report

**Audit Date:** 25 December 2026  
**Scope:** Full independent verification prior to public GitHub publication  
**Constraint:** Original raw files in `dataset/` were accessed strictly read-only and never modified.

---

## 1. Audit Methodology

Rather than trusting outputs from `src/` or `data/processed/`, an **independent standalone audit script** (`scratch/independent_audit.py` with **zero imports from `src/`**) loaded every raw CSV/JSON file directly from `dataset/` and recomputed:
- Data-quality counts (Q1, Q10, Q11) and order-of-operations sensitivity (`dedup → drop test` vs `drop test → dedup`).
- All remaining business questions (Q2–Q9, Q12) with refund linkage and IST timezone conversion.
- Complete unit economics (goods margin, discounts, delivery fees, rider costs, packaging costs, refund sensitivities, and the 896-row store-night spine).
- Randomization balance (SRM, account tenure), ITT hypothesis tests, Welch 95% CIs, and store-night cost allocation across experiment arms.
- Counterfactual math for ₹25 fee restoration (checked for double-counting down to floating-point precision) and Hyderabad/Gurugram 4 → 2 store consolidation, plus two conservative baselines (**Control-arm scaled to 42,000 users** and **Week 8 post-novelty run-rate**).
- Weekly prediction-interval aggregation math in `forecast_next_4w_weekly.csv`.
- Cross-artifact consistency scan across `README.md`, `reports/*.md`, `src/build_pdf_report.py`, `notebooks/*.ipynb`, `sql/*.sql`, and `dashboard/**/*.py`.

---

## 2. Checks Performed & Independent Verification Results

| # | Area Audited | Independent Check Result | Status |
|---|---|---|---|
| 1 | **Q1–Q12 recalculation from raw `dataset/`** | Exact match on all 12 answers (`Q1=316,981`; `Q2` total `₹95,121,024.41`; `Q3=16.8904%`; `Q4=₹475.08 / ₹575.30`; `Q5=80.31% / 66.58%`; `Q6=−₹21.52 / +₹97.17`; `Q7=Hyderabad −₹52.14`; `Q8=85.72%`; `Q9=2.72% / 1.81%`; `Q10=3,702` dedup-first [`3,685` drop-test-first]; `Q11=102,224`; `Q12=0.7467 vs 0.6501, +14.85%`). | **PASS** |
| 2 | **Contribution-margin & zero-order store-nights** | Exact match: Night goods margin `₹102.13`, delivery fee `₹11.58`, rider `₹58.00`, packaging `₹7.00`, fixed store-night cost `₹2,060,800` (`16 × 56 × ₹2,300`, `0` zero-order nights, min 10, max 66 orders/store-night). Refund sensitivities exact (`−₹24.36` at 22% GM lost; `−₹34.44` at 100% refund absorbed). Sum of `store_alloc` across both experiment arms equals `₹2,060,800.00` exactly. | **PASS** |
| 3 | **Experiment randomization, ITT, CIs & p-values** | SRM `p = 0.3389` (21,098 vs 20,902). Account tenure `253.617` vs `256.569` days (`p = 0.0088`, ~1.1% diff). ITT night orders/user diff `= +0.096577`, 95% CI `[0.066960, 0.126193]`, `t = 6.3914`, `p = 1.6610e−10` — matches `experiment_summary.csv` and bootstrap CI `[0.0679, 0.1260]`. | **PASS** (see Issue #5 on negative `pct_lift` labeling) |
| 4 | **₹25 delivery-fee counterfactual (double-count check)** | Verified `(rev_at_25 − net_rev) − (25.0 − delivery_fee)` max absolute error `= 2.84e−14`. Adding ₹25 on 15,754 free-delivery orders (`+₹393,850`) lifts 8-week Night CM from `−₹631,513.43` to `−₹237,663.43`. Discounts (`₹318,078.94`), rider, packaging, and fixed store costs are untouched — **zero double-counting**. | **PASS** |
| 5 | **Hyderabad & Gurugram consolidation scenario** | Simulator formula in `dashboard/pages/3_Unit_Economics.py` verified exact: Ben (4s, 100%) `+₹115,659.28`, Mum (4s, 100%) `+₹38,228.42`, Gur (2s, 85%) `+₹15,394.54`, Hyd (2s, 85%) `+₹12,427.00` → **Total `+₹181,709.24` (`+₹1.82 L`)**. Break-even retention: **80.21% (Gur)**, **81.09% (Hyd)**. Conservative sensitivities: Control-scaled 42k users = **`+₹58,217` / 8 wks**; Week 8 post-novelty = **`+₹138,330` / 8 wks**. | **CORRECTED** (Issues #1, #3) |
| 6 | **Annualized profit projections & CFO memo** | `52 / 8 = 6.5×`: actual `−₹6.315 L × 6.5 = −₹41.05 L`; ₹25 fee only `−₹2.377 L × 6.5 = −₹15.45 L`; recommended (8-wk avg, 85% H/G) **`+₹1.817 L × 6.5 = +₹11.81 L`**; Wk 8 rec `+₹8.99 L`; control-scaled rec `+₹3.78 L`. | **CORRECTED** (Issue #1) |
| 7 | **Dashboard vs validated outputs** | Zero stale hardcoded numbers (`2.05`, `13.3`, `14.43`, `35%`, `912`) found across all 8 Streamlit files; simulator reproduces `₹181,709.24` exactly. | **PASS** (clarity captions added for Issues #4 & #5) |
| 8 | **README, PDF, SQL & notebooks agreement** | All 5 notebooks have `20/20` code cells executed with `0` errors. SQL queries agree with Python (`21/21` checks passed). Narrative discrepancies between prose and computed outputs were caught and corrected. | **CORRECTED** (Issues #1–#3) |
| 9 | **Automated tests (`pytest` & Streamlit `AppTest`)** | Re-run after edits: see Section 5 below. | **PASS** |

---

## 3. Real Issues Discovered

| ID | Severity | Location | Issue Discovered |
|---|---|---|---|
| **AUD-01** | **High** | `reports/cfo_memo.md`, `README.md`, `src/build_pdf_report.py` (`zippto_final_report.pdf`) | **Arithmetic overstatement in recommended scenario:** Prose claimed **`+₹2.05 L` / 8 weeks (`+₹13.3 L` annualized)**, whereas the exact computation (and dashboard simulator!) yields **`+₹1,81,709` (`+₹1.82 L` / 8 weeks; `+₹11.81 L` annualized at `6.5×`)**. Overstated by `₹23,291` per 8 weeks (`₹1.51 L`/yr) due to rounded mental math omitting part of the 15% variable-margin loss on consolidated Hyd/Gur hubs. |
| **AUD-02** | **Medium** | `reports/cfo_memo.md` | **Overstated margin of safety on store consolidation:** Memo claimed *"if shutting 2 stores/city loses >35% of demand, hubs stay below break-even."* Exact break-even retention for 2 stores at ₹25 fee is **81.09% (Hyd)** and **80.21% (Gur)** — only a **19–20% demand loss** wipes out profit! |
| **AUD-03** | **Medium** | `reports/business_analysis.md` | **Night share of Net GMV error:** Text stated **`14.43%`**, whereas exact `Night Net GMV / Total Net GMV = ₹13,561,155.98 / ₹95,121,024.41 = 14.26%` (`14.37%` is gross GMV share). |
| **AUD-04** | **Medium** | `src/forecasting.py` (`forecast_next_4w_weekly.csv`), `reports/business_analysis.md`, `dashboard/pages/5_Forecasting.py` | **Overly wide weekly prediction interval aggregation:** `weekly_fc` summed daily `lower_95` and `upper_95` (`12,127–14,742`, ±1,307), implicitly assuming perfect +1.0 correlation across daily errors. Under independent daily residuals (`σ ≈ 23.83`), the 28-day total 95% PI is **±247 orders** (`~13,188–13,682`). |
| **AUD-05** | **Low** | `data/processed/experiment_summary.csv`, `dashboard/pages/4_Experiment_Analysis.py`, `reports/business_analysis.md` | **Misleading sign on negative-denominator `pct_lift`:** For `Night CM per assigned user` (`−24.58 / −5.41 − 1 = +354.64%`) and `Night CM per order` (`+295.84%`), positive `pct_lift` actually means **4.55× / 3.96× larger loss**, not improvement. |
| **AUD-06** | **Low (Visual)** | `reports/figures/04_experiment_novelty_decay.png`, `06_night_demand_forecast.png` | **Truncated y-axes on line charts:** Figure 04 left panel (`y = 0.078–0.110`) and Figure 06 (`y = 400–650`) do not start at zero. Standard for zoomed trend inspection, but visually amplifies slopes and should be read alongside the exact percentage/axis labels. |
| **AUD-07** | **Low (Assumption)** | `reports/cfo_memo.md`, `README.md` | **Control-scaled & Week 8 sensitivity omitted:** Headline scenario assumed 8-week average demand stayed intact after removing free delivery. Under the stricter **Control-arm scaled to 42,000 users** baseline, Mumbai turns slightly negative (`−₹6,086`/8 wks) and total recommended CM drops to **`+₹0.58 L`/8 wks (`+₹3.78 L`/yr)**. |

---

## 4. Corrections Made

1. **`reports/cfo_memo.md`:** Corrected recommended projection from `+₹2.05 L / +₹13.3 L` to **`+₹1.82 L / +₹11.81 L`**, added explicit rows for **Week 8 post-novelty (`+₹1.38 L / +₹8.99 L`)** and **Control-scaled 42k users (`+₹0.58 L / +₹3.78 L`)**, explicitly labeled **85% retention as an illustrative planning assumption**, and fixed break-even demand-loss threshold from `>35%` to **`>19–20%` (80.2% Gur / 81.1% Hyd)**.
2. **`reports/business_analysis.md`:** Corrected Night Net GMV share (`14.43%` → **`14.26%`**), clarified `4.55× / 3.96× larger loss` wording in the experiment table, and annotated the forecast weekly PI as a conservative summed-daily envelope alongside the independent-error `±247` approximation.
3. **`README.md`:** Updated headline verdict projection to **`+₹1.82 L (+₹11.81 L annualized)`** with the conservative range (`+₹0.58 L to +₹1.38 L / 8 wks`) and explicit 85% assumption label.
4. **`src/build_pdf_report.py` & `reports/zippto_final_report.pdf`:** Corrected recommended projection, break-even retention thresholds, PI caveat, and negative-denominator `pct_lift` note, then **rebuilt the PDF**.
5. **`dashboard/pages/4_Experiment_Analysis.py`:** Added explicit caption warning that positive `pct_lift` on negative CM metrics indicates a **larger loss**.
6. **`dashboard/pages/5_Forecasting.py`:** Added explicit caption explaining the conservative summed-daily 95% PI envelope vs independent-error `±247` orders.

---

## 5. Final Validation Results

- **Independent raw-to-final audit script:** All Q1–Q12, unit economics, store-night spine, experiment tests, and counterfactual double-count checks passed (`max abs error = 2.84e−14`).
- **Automated `pytest` suite:** **15/15 passed**.
- **Streamlit `AppTest` smoke test:** **8/8 pages passed with 0 exceptions**.
- **Notebooks:** **5/5 notebooks** (`20/20` code cells) executed cleanly with `0` errors.
- **PDF report:** Rebuilt cleanly at `reports/zippto_final_report.pdf`.
- **Stale-number grep check:** Zero occurrences of `2.05`, `13.3`, `14.43`, or `>35%` remain in `README.md`, `reports/cfo_memo.md`, `reports/business_analysis.md`, `src/build_pdf_report.py`, or `dashboard/`.
- **Git cleanliness:** Original `dataset/` and large binary `*.parquet` / `*.duckdb` files are excluded via `.gitignore`.

---

## 6. Remaining Limitations (Transparent Disclosure)

1. **Consolidation retention is unmeasured:** Halving dark stores in Hyderabad and Gurugram has a narrow profit cushion (**80.2%–81.1%** break-even retention); pilot before permanent closure.
2. **Post-experiment fee churn:** While Week 8 showed `−0.03%` lift (`p = 0.994`), ending a free perk after 8 weeks could trigger short-term churn not captured in static A/B averages.
3. **Minor baseline tenure imbalance:** `signup_days_before_launch` differed by ~3 days (`253.6` vs `256.6`, `p = 0.0088`) due to `N = 42,000` power; practically negligible (~1.1%).
4. **Zoomed chart axes:** Figures 04 (left) and 06 use non-zero y-axis origins to make trend/seasonality visible.
5. **Summed-daily forecast CSV:** `data/processed/forecast_next_4w_weekly.csv` intentionally remains untouched as a conservative upper/lower envelope; both interpretations are now documented in the report, PDF, and dashboard.
6. **Streamlit deprecation notice:** `use_container_width=True` logs deprecation warnings on Streamlit 1.69 (functionality unaffected).
7. **Deployment artifact note:** Because `dataset/`, `*.parquet`, and `*.duckdb` are gitignored, Streamlit Community Cloud deployment requires either fetching processed artifacts from private cloud storage or running locally after `python -m src.run_pipeline`.

---

## 7. GitHub Publication Readiness Verdict

**YES — READY FOR PUBLIC GITHUB PUBLICATION.**  
All quantitative discrepancies identified by this independent audit have been corrected across prose, PDF, README, and dashboard captions; all tests and smoke checks pass; raw source data remains untouched and excluded from Git; and every assumption and limitation is disclosed transparently.

---

## 8. Post-Audit Updates (25–26 December 2026)

Following the initial audit snapshot above (which passed `15/15` analytics tests), the following deployment and layout improvements were added and verified:
- **Deployment-safe bootstrap:** Added `src/bootstrap.py`, `src/package_processed_bundle.py`, `.streamlit/secrets.toml.example`, and `data/processed/cost_params.json` (eliminating the hidden `dataset/cost_sheet.json` dependency on Page 3), with `@st.cache_resource` initialization and graceful `st.error` handling across all 8 dashboard pages.
- **Google Drive support:** Added `gdown>=5.2.0` (`gdown 7.0.1` compatible — no removed `fuzzy=` arg), support for both `/file/d/<ID>/view` and `/uc?export=download&id=<ID>` links, HTML detection, and `zipfile.is_zipfile()` validation before extraction.
- **Expanded automated tests:** Added `tests/test_bootstrap.py` (+15 tests) → full suite now stands at **30/30 `pytest` passing**.
- **PDF layout fix:** Wrapped all ReportLab table cells in `Paragraph` objects in `src/build_pdf_report.py`, stacked Q2 city Net GMV lines cleanly, eliminated the Page 3 orphan spillover (clean **5-page** PDF), and removed mid-word truncation in Bonus A labels.
