"""End-to-end reproducible runner for the Zippto Night Owl analytics pipeline."""
from __future__ import annotations

import json

from src.cleaning import clean_dataset, save_and_build_duckdb
from src.config import PROCESSED_DATA_DIR, ensure_output_dirs
from src.experiment import analyze_experiment
from src.forecasting import run_night_forecast
from src.ingestion import load_raw_dataset
from src.metrics import (
    build_business_answers_summary,
    compute_python_questions,
    execute_sql_questions,
)
from src.spillover import analyze_daytime_spillover
from src.unit_economics import compute_unit_economics


def run_all() -> None:
    """Execute ingestion, cleaning, DuckDB build, Q1–Q12, unit economics, experiment, spillover, forecast."""
    ensure_output_dirs()
    print("[1/6] Loading raw dataset from dataset/ (read-only)...")
    raw = load_raw_dataset()

    print("[2/6] Running auditable cleaning pipeline & building DuckDB warehouse...")
    cleaned = clean_dataset(raw)
    save_and_build_duckdb(raw, cleaned)
    (PROCESSED_DATA_DIR / "cleaning_diagnostics.json").write_text(
        json.dumps(cleaned.diagnostics, indent=2), encoding="utf-8"
    )
    # Persist read-only copy of cost_sheet.json so deployed dashboards don't require dataset/
    (PROCESSED_DATA_DIR / "cost_params.json").write_text(
        json.dumps(raw.cost_sheet, indent=2), encoding="utf-8"
    )

    print("[3/6] Computing Q1-Q12 in DuckDB SQL & Python and reconciling...")
    sql_res = execute_sql_questions()
    py_res = compute_python_questions(
        cleaned.delivered_orders,
        cleaned.store_nights,
        raw.experiment_assignment,
        cleaned.diagnostics,
    )
    ans_df = build_business_answers_summary(sql_res, py_res)
    print(ans_df.to_string(index=False))

    print("\n[4/6] Modeling unit economics & break-even...")
    ue = compute_unit_economics(cleaned.delivered_orders, cleaned.store_nights)
    print(ue["night_day"][["period", "orders", "aov_gmv", "net_rev_per_order", "rider_cost_per_order", "packaging_cost_per_order", "night_store_cost_per_order", "cm_per_order", "contribution_margin"]].to_string(index=False))

    print("\n[5/6] Running experiment (ITT + tests + bootstrap + novelty) & spillover...")
    exp = analyze_experiment(cleaned.delivered_orders, raw.customers, raw.experiment_assignment)
    print(exp["summary"][["metric", "free_delivery", "control", "pct_lift", "p_value", "statistically_significant"]].to_string(index=False))
    sp = analyze_daytime_spillover(cleaned.delivered_orders, raw.customers, raw.experiment_assignment)
    print("\nSpillover summary:")
    print(sp["summary"][["analysis", "group_a_mean", "group_b_mean", "difference", "p_value"]].to_string(index=False))

    print("\n[6/6] Running 4-week night demand forecast...")
    fc = run_night_forecast(cleaned.delivered_orders)
    print(fc["eval"].to_string(index=False))
    print(fc["weekly_forecast"].to_string(index=False))
    print("\nPipeline complete! All outputs saved under data/processed/.")


if __name__ == "__main__":
    run_all()
