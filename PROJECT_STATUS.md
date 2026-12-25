# Project Status — Zippto Night Owl Analytics

- [x] Inspect existing `zippto/dataset/` directory, `README.md`, `questions.md`, and all CSV/JSON schemas (read-only preserved)
- [x] Build modular ingestion & auditable cleaning pipeline (`src/ingestion.py`, `src/cleaning.py`, `sql/cleaning.sql`)
- [x] Build DuckDB warehouse (`data/processed/zippto.duckdb`) with complete 896-row store-night spine
- [x] Answer all 12 business questions in both DuckDB SQL and Pandas Python with 21/21 reconciliation passing
- [x] Build full contribution-margin, hourly, city, refund sensitivity, and break-even model (`src/unit_economics.py`, `sql/unit_economics.sql`)
- [x] Run ITT experiment analysis: balance/SRM, chi-square, Welch's t-test, bootstrap 95% CIs, city split, and 8-week novelty decay (`src/experiment.py`, `sql/experiment_analysis.sql`)
- [x] Bonus A: Daytime spillover analysis — randomized ITT + frequency-stratified DiD (`src/spillover.py`)
- [x] Bonus B: 4-week night demand forecast w/ 14-day time-based holdout (`src/forecasting.py`)
- [x] Bonus C: Ask-the-Data validated DuckDB SQL chat interface (`dashboard/pages/7_Ask_the_Data.py`)
- [x] Build polished 8-page Streamlit dashboard with dynamic global sidebar filters (`dashboard/`)
- [x] Generate high-DPI static figures (`reports/figures/`)
- [x] Generate & execute all 5 Jupyter notebooks (`notebooks/01–05_*.ipynb`)
- [x] Write `data_quality_report.md`, `answers_table.md`, `business_analysis.md`, `cfo_memo.md`, `ai_judgment.md`
- [x] Generate executive PDF report (`reports/zippto_final_report.pdf`)
- [x] Pass automated `pytest` suite (`15/15` passing)
- [x] Smoke-test Streamlit dashboard pages & verify GitHub-ready repo structure
- [ ] Publish to public GitHub repository (requires user GitHub credentials / remote creation)
- [ ] Deploy to Streamlit Community Cloud (requires user account + private artifact storage decision)
