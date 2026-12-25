"""Programmatically generate and execute the 5 reproducible Jupyter notebooks."""
from __future__ import annotations

from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

from src.config import PROJECT_ROOT

NB_DIR: Path = PROJECT_ROOT / "notebooks"


def _make_nb(cells: list, filename: str, execute: bool = True) -> Path:
    nb = new_notebook(cells=cells, metadata={"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}})
    NB_DIR.mkdir(parents=True, exist_ok=True)
    path = NB_DIR / filename
    if execute:
        client = NotebookClient(nb, timeout=180, kernel_name="python3", resources={"metadata": {"path": str(PROJECT_ROOT)}})
        client.execute()
    with path.open("w", encoding="utf-8") as f:
        nbformat.write(nb, f)
    print(f"Saved executed notebook: {path}")
    return path


def build_all_notebooks() -> None:
    setup_cell = """import sys
from pathlib import Path
ROOT = Path.cwd()
if ROOT.name == 'notebooks':
    ROOT = ROOT.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import pandas as pd
import numpy as np
import duckdb
from src.config import RAW_DATA_DIR, PROCESSED_DATA_DIR, DUCKDB_PATH
"""

    # 01 Data Exploration
    _make_nb([
        new_markdown_cell("# 01. Zippto Night Owl — Raw Data Exploration\nRead-only inspection of all CSV/JSON files in `dataset/`, schemas, row counts, null profiles, and anomaly discovery."),
        new_code_cell(setup_cell),
        new_code_cell("""from src.ingestion import load_raw_dataset
raw = load_raw_dataset()
for name in ['orders', 'customers', 'stores', 'riders', 'experiment_assignment', 'cost_rider_by_hour']:
    df = getattr(raw, name)
    print(f'{name}: shape={df.shape}, nulls={df.isna().sum()[df.isna().sum()>0].to_dict()}, exact_dups={df.duplicated().sum()}')
print('cost_sheet:', raw.cost_sheet)"""),
        new_code_cell("""o = raw.orders
print('Status counts:\\n', o['status'].value_counts())
print('\\nSource system counts:\\n', o['source_system'].value_counts())
print('\\nRaw city spellings (13 variants):\\n', o['city'].value_counts())
print('\\nUnique order_id:', o['order_id'].nunique(), 'Duplicate order_id rows:', o.duplicated('order_id').sum())
print('Exact duplicate rows:', o.duplicated().sum())
print('is_test=True raw rows:', o['is_test'].sum())"""),
        new_code_cell("""print('Sample cross-system duplicate order_id:')
dup_id = o.loc[o.duplicated('order_id', keep=False) & (o['source_system']=='legacy_pos'), 'order_id'].iloc[0]
display(o[o['order_id']==dup_id])"""),
    ], "01_data_exploration.ipynb")

    # 02 Data Cleaning
    _make_nb([
        new_markdown_cell("# 02. Zippto Night Owl — Auditable Data Cleaning\nDemonstrates UTC→IST conversion, city canonicalization, deduplication, QA test removal, refund linking (+6h lag discovery), and the store-night fixed-cost spine."),
        new_code_cell(setup_cell),
        new_code_cell("""dq = pd.read_csv(PROCESSED_DATA_DIR / 'cleaning_summary.csv')
display(dq)"""),
        new_code_cell("""import json
diag = json.loads((PROCESSED_DATA_DIR / 'cleaning_diagnostics.json').read_text(encoding='utf-8'))
for k, v in diag.items():
    print(f'{k}: {v}')"""),
        new_code_cell("""con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
print('DuckDB tables:')
display(con.execute('SELECT table_name, estimated_size FROM duckdb_tables() ORDER BY table_name').df())
con.close()"""),
    ], "02_data_cleaning.ipynb")

    # 03 Business Analysis
    _make_nb([
        new_markdown_cell("# 03. Zippto Night Owl — 12 Business Questions & Unit Economics\nExecutes and reconciles all 12 DuckDB SQL queries alongside hourly, city, and break-even contribution margin tables."),
        new_code_cell(setup_cell),
        new_code_cell("""ans = pd.read_csv(PROCESSED_DATA_DIR / 'business_answers.csv')
display(ans)"""),
        new_code_cell("""print('SQL vs Python Reconciliation:')
rec = pd.read_csv(PROCESSED_DATA_DIR / 'sql_python_reconciliation.csv')
print('All passed:', rec['passed'].all(), f'({len(rec)} checks)')
display(rec)"""),
        new_code_cell("""print('Night vs Day Unit Economics:')
display(pd.read_csv(PROCESSED_DATA_DIR / 'unit_economics_night_day.csv'))
print('City x Period Unit Economics:')
display(pd.read_csv(PROCESSED_DATA_DIR / 'unit_economics_city.csv'))
print('Night Break-even Table:')
display(pd.read_csv(PROCESSED_DATA_DIR / 'unit_economics_breakeven.csv'))"""),
    ], "03_business_analysis.ipynb")

    # 04 Experiment Analysis
    _make_nb([
        new_markdown_cell("# 04. Zippto Night Owl — Free-Delivery Experiment & Daytime Spillover\nIntention-to-treat (ITT) evaluation, randomization balance checks, bootstrap 95% CIs, weekly novelty decay, and Bonus A daytime spillover analysis."),
        new_code_cell(setup_cell),
        new_code_cell("""print('Randomization Balance:')
display(pd.read_csv(PROCESSED_DATA_DIR / 'experiment_balance.csv'))"""),
        new_code_cell("""print('ITT Experiment Summary:')
display(pd.read_csv(PROCESSED_DATA_DIR / 'experiment_summary.csv'))"""),
        new_code_cell("""print('Weekly Novelty Effect (Launch Weeks 1-8):')
display(pd.read_csv(PROCESSED_DATA_DIR / 'experiment_weekly.csv'))
print('City-Level Experiment Breakdown:')
display(pd.read_csv(PROCESSED_DATA_DIR / 'experiment_city.csv'))"""),
        new_code_cell("""print('Bonus A — Daytime Spillover Summary:')
display(pd.read_csv(PROCESSED_DATA_DIR / 'spillover_analysis.csv'))
print('Stratified DiD by Pre-Launch Frequency:')
display(pd.read_csv(PROCESSED_DATA_DIR / 'spillover_strata.csv'))"""),
    ], "04_experiment_analysis.ipynb")

    # 05 Forecasting
    _make_nb([
        new_markdown_cell("# 05. Zippto Night Owl — Four-Week Night Demand Forecast (Bonus B)\nCompares Seasonal Naive, Holt-Winters, and Ridge Regression (trend + day-of-week) on a 14-day time-based holdout and forecasts Weeks 17–20."),
        new_code_cell(setup_cell),
        new_code_cell("""print('14-Day Holdout Model Evaluation:')
display(pd.read_csv(PROCESSED_DATA_DIR / 'forecast_eval.csv'))"""),
        new_code_cell("""print('Next 4 Weeks Forecast (Aggregated Weekly):')
display(pd.read_csv(PROCESSED_DATA_DIR / 'forecast_next_4w_weekly.csv'))
print('First 7 Forecasted Days:')
display(pd.read_csv(PROCESSED_DATA_DIR / 'forecast_next_4w.csv').head(7))"""),
    ], "05_forecasting.ipynb")


if __name__ == "__main__":
    build_all_notebooks()
