"""Reconciliation tests ensuring DuckDB SQL and Pandas Python match identically."""
from __future__ import annotations

import pandas as pd

from src.config import PROCESSED_DATA_DIR
from src.metrics import execute_sql_questions


def test_sql_vs_python_reconciliation_all_passed():
    rec = pd.read_csv(PROCESSED_DATA_DIR / "sql_python_reconciliation.csv")
    assert len(rec) >= 20
    assert rec["passed"].all(), f"Reconciliation mismatches:\n{rec[~rec['passed']]}"


def test_all_12_sql_queries_execute_cleanly():
    res = execute_sql_questions()
    expected_qids = {f"Q{i}" for i in range(1, 13)}
    assert set(res.keys()) == expected_qids
    for qid, df in res.items():
        assert len(df) > 0, f"{qid} returned empty result"


def test_night_day_totals_reconcile_to_delivered_since_launch():
    nd = pd.read_csv(PROCESSED_DATA_DIR / "unit_economics_night_day.csv")
    city = pd.read_csv(PROCESSED_DATA_DIR / "unit_economics_city.csv")
    hourly = pd.read_csv(PROCESSED_DATA_DIR / "unit_economics_hourly.csv")

    assert nd["orders"].sum() == city["orders"].sum() == hourly["orders"].sum()
    assert abs(nd["contribution_margin"].sum() - city["contribution_margin"].sum()) < 1e-1
    assert abs(nd["contribution_margin"].sum() - hourly["contribution_margin"].sum()) < 1e-1
