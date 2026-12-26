# Zippto Night Owl — End-to-End Business Analytics & Strategy

> **Business Question:** Should Zippto (a 10-minute grocery delivery platform) continue, modify, expand, or discontinue its midnight-to-4 AM **Night Owl** delivery strategy?

**Verdict: `MODIFY`** — End the free-delivery subsidy immediately, restore the **₹25 night delivery fee**, keep **Bengaluru & Mumbai** live (both turn profit-positive under ₹25 fees), and consolidate **Hyderabad & Gurugram** from 4 → 2 night hub stores each. Based on 8-week demand and an **assumed 85% retention** in consolidated hubs, projected 8-week CM shifts from **−₹6.32 L → +₹1.82 L** (**+₹11.81 L annualized** vs −₹41.05 L loss run-rate); conservative control-scaled / Week 8 checks yield **+₹0.58 L to +₹1.38 L** per 8 weeks.

---

## Key Findings at a Glance

| Metric | Result | Business Meaning |
|---|---|---|
| Clean Delivered Orders (16 wks) | **316,981** | 143,255 pre-launch + 173,726 post-launch |
| Night Order Share (Wk 9–16) | **16.89%** (29,343 / 173,726) | Meaningful midnight demand, ₹475.08 AOV (−17.4% vs Day) |
| Contribution Margin / Order | **Night: −₹21.52** \| **Day: +₹97.17** | −₹6.32 L total Night loss (incl. ₹20.61 L fixed store-night cost) |
| Worst City (Night CM / order) | **Hyderabad: −₹52.14** | Hyd & Gurugram (−₹50.65) drive **83.8%** of total Night loss |
| Night Repeat Rate (≥2 orders) | **85.72%** (7,687 / 8,968) | Strong repeat engagement among night adopters |
| On-Time Delivery % | **Night: 80.31%** \| **Day: 66.58%** | Reflects wider **15-min promise** at night (avg 12.5m vs 9.1m Day) |
| Refund Rate (Refunded / GMV) | **Night: 2.72%** \| **Day: 1.81%** | 1.50× higher refund rate during night operations |
| Experiment ITT Lift (Q12) | **+14.85%** (0.7467 vs 0.6501) | Novelty decayed from **+36.6% (Wk 1) → −0.03% (Wk 8, p=0.994)** |
| Daytime Spillover (Bonus A) | **Δ = +0.039 day orders (p = 0.125)** | No evidence night delivery creates daytime habits |
| 4-Week Demand Forecast (Bonus B) | **13,435 orders (Wk 17–20)** | Ridge Regression (Trend + DoW), 14d holdout RMSE 26.59, MAPE 4.54% |

![Night vs Day Unit Economics Bridge](reports/figures/01_unit_economics_bridge.png)

![Experiment Novelty Decay](reports/figures/04_experiment_novelty_decay.png)

---

## Repository Structure

```text
zippto/
├── dataset/                    # Read-only raw dataset (gitignored; see Dataset Placement below)
├── data/
│   └── processed/              # Cleaned parquet, DuckDB warehouse (regenerated), and summary CSVs
├── sql/
│   ├── schema.sql              # DuckDB warehouse documentation
│   ├── cleaning.sql            # Auditable SQL cleaning equivalent
│   ├── business_questions.sql  # Executable Q1–Q12 DuckDB SQL queries
│   ├── unit_economics.sql      # Hourly & city profitability SQL
│   └── experiment_analysis.sql # ITT experiment & weekly novelty SQL
├── src/
│   ├── config.py               # Relative paths & cost-sheet loader
│   ├── ingestion.py            # Read-only raw CSV/JSON loader
│   ├── cleaning.py             # UTC→IST conversion, dedup, refund linking, store-night spine
│   ├── metrics.py              # Q1–Q12 in DuckDB SQL + Pandas + reconciliation
│   ├── unit_economics.py       # Margin waterfall, hourly/city/break-even modeling
│   ├── experiment.py           # Balance checks, ITT tests, bootstrap 95% CIs, novelty
│   ├── spillover.py            # Bonus A: Causal ITT + stratified DiD spillover
│   ├── forecasting.py          # Bonus B: 4-week forecast w/ 14-day holdout
│   ├── generate_figures.py     # High-DPI static charts
│   ├── generate_notebooks.py   # Generates & executes all 5 Jupyter notebooks
│   ├── build_pdf_report.py     # Executive PDF generator
│   ├── bootstrap.py            # Deployment-safe data guard & gdown/HTTP bundle fetcher
│   ├── package_processed_bundle.py # Builds processed_bundle.zip for private storage
│   └── run_pipeline.py         # Single-command end-to-end runner
├── .streamlit/
│   ├── config.toml             # Streamlit theme & server config
│   └── secrets.toml.example    # Placeholder secrets template (never commit real secrets)
├── dashboard/
│   ├── app.py                  # Executive Overview + global sidebar filters
│   ├── utils.py                # Cached loaders, bootstrap guard, filters, Plotly theme, DuckDB runner
│   └── pages/                  # 7 analytical subpages (incl. Bonus C Ask the Data)
├── notebooks/                  # 5 executed Jupyter notebooks (01–05)
├── reports/
│   ├── data_quality_report.md
│   ├── answers_table.md
│   ├── business_analysis.md
│   ├── cfo_memo.md
│   ├── ai_judgment.md
│   ├── final_audit.md
│   ├── figures/
│   └── zippto_final_report.pdf
├── tests/                      # 30 automated pytest checks (15 analytics + 15 bootstrap/deployment)
├── requirements.txt
├── PROJECT_STATUS.md
└── .gitignore
```

---

## Dataset Placement (Important for Public GitHub)

To respect dataset redistribution terms, raw source files in `dataset/` are **excluded from git via `.gitignore`**. Place the extracted v1.1 dataset locally at:

```text
zippto/dataset/
├── cost_rider_by_hour.csv
├── cost_sheet.json
├── customers.csv
├── experiment_assignment.csv
├── orders.csv
├── questions.md
├── README.md
├── riders.csv
└── stores.csv
```

All scripts, SQL queries, notebooks, and dashboard pages use **relative paths** anchored to the repository root.

---

## Quickstart & Reproducibility

```bash
# 1. Create virtual environment and install dependencies
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Run the full end-to-end pipeline (cleaning, DuckDB build, Q1–Q12, UE, experiment, spillover, forecast)
python -m src.run_pipeline

# 3. Generate report figures, executed notebooks, and executive PDF
python -m src.generate_figures
python -m src.generate_notebooks
python -m src.build_pdf_report

# 4. Run automated validation suite (30 tests)
pytest -v

# 5. Launch the interactive 8-page Streamlit dashboard
streamlit run dashboard/app.py
```

---

## Methodology Highlights

- **Timezone-first cleaning:** Standardize 13 raw city spellings and convert `102,224` UTC (`legacy_pos`) timestamps to IST (`Asia/Kolkata`) *before* deduplicating — catching **3,702 duplicate `order_id`s** instead of just 1,133 exact duplicates and fixing **15,484** midnight-window classification errors.
- **Parent-linked refunds:** Every refund carries an exact **+6 hour (+360 min)** lag; linking via `-R` strip prevents **4,303** refunds from crossing Night/Day boundaries, **33** from crossing the launch cutoff, and **16 phantom zero-order store-nights** on `2026-11-23`.
- **Dual-engine reconciliation:** All 21 checks between DuckDB SQL (`sql/business_questions.sql`) and Pandas Python (`src/metrics.py`) pass with exact agreement.
- **Full deliverables:** See [`reports/cfo_memo.md`](reports/cfo_memo.md), [`reports/answers_table.md`](reports/answers_table.md), [`reports/data_quality_report.md`](reports/data_quality_report.md), [`reports/business_analysis.md`](reports/business_analysis.md), [`reports/ai_judgment.md`](reports/ai_judgment.md), [`reports/final_audit.md`](reports/final_audit.md), and [`reports/zippto_final_report.pdf`](reports/zippto_final_report.pdf).

---

## Streamlit Community Cloud Deployment

Because the raw dataset (`dataset/`) and large binary artifacts (`*.parquet`, `*.duckdb`) are kept out of the public GitHub repository, **all 8 dashboard pages initialize through a single cached bootstrap guard** (`src/bootstrap.py` + `require_data_ready()` in `dashboard/utils.py`):

1. **Fast path:** If all 22 required files in `data/processed/` exist, the dashboard starts immediately.
2. **Local raw rebuild:** If `dataset/` contains the original 9 files, the dashboard runs `python -m src.run_pipeline` once and caches the result via `@st.cache_resource`.
3. **Streamlit Cloud (private storage via Secrets):** Fetches a ZIP archive once per server boot — no raw files committed publicly, no dummy fallback data, and no repeated rebuilds on page refresh.

### Exact Steps to Deploy on Streamlit Community Cloud

1. **Build the processed bundle locally** (contains only processed outputs — zero raw `dataset/` files):
   ```bash
   python -m src.run_pipeline
   python -m src.package_processed_bundle
   ```
   This creates `processed_bundle.zip` (gitignored).
2. **Upload `processed_bundle.zip` to permitted private storage** (e.g., AWS S3 presigned URL, GCS, Cloudflare R2, or a private GitHub Release asset).
3. **Deploy the app on Streamlit Community Cloud:**
   - Repository: `Keerthivarman-S-D/zippto`
   - Branch: `main`
   - Main file path: `dashboard/app.py`
4. **Configure App Settings → Secrets** (see [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example)):
   ```toml
   # Option A (Recommended — fastest startup):
   ZIPPTO_PROCESSED_BUNDLE_URL = "https://your-private-storage.example.com/processed_bundle.zip"

   # Option B (Alternative — downloads raw ZIP and runs the pipeline once on startup):
   # ZIPPTO_DATASET_URL = "https://your-private-storage.example.com/zippto_dataset.zip"

   # Optional Bearer token if your storage URL requires authorization:
   # ZIPPTO_DATA_AUTH_TOKEN = "your-token-here"
   ```
   *Google Drive links* (`https://drive.google.com/file/d/<FILE_ID>/view` or `https://drive.google.com/uc?export=download&id=<FILE_ID>`) are downloaded automatically via `gdown` when shared as **Anyone with the link (Viewer)**. All downloaded archives are validated with `zipfile.is_zipfile()` and zip-slip checked before extraction.
5. Click **Reboot app**. If secrets are missing or a download fails, every dashboard page displays a clear error listing the exact missing files and setup steps instead of crashing or showing fabricated numbers.

### Required Artifacts (`REQUIRED_PROCESSED_FILES` in `src/config.py`)

- Binary/DB: `delivered_orders.parquet`, `store_nights.parquet`, `zippto.duckdb`
- Config/JSON: `cost_params.json` *(copied from `dataset/cost_sheet.json` so Page 3 never requires `dataset/`)*, `cleaning_diagnostics.json`
- Summary CSVs (17 files): `business_answers.csv`, `unit_economics_*.csv`, `experiment_*.csv`, `spillover_*.csv`, `forecast_*.csv`, `cleaning_summary.csv`, `sql_python_reconciliation.csv`
