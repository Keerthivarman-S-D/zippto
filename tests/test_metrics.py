"""Automated tests for business metrics, unit economics, and experiment tables."""
from __future__ import annotations

import pandas as pd

from src.config import PROCESSED_DATA_DIR, load_cost_sheet


def test_cost_sheet_unit_economics_formula():
    cs = load_cost_sheet()
    gm_rate = float(cs["gross_margin_on_goods"])
    pkg = float(cs["packaging_cost_per_order"])
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")

    expected_rev = gm_rate * (delivered["gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    assert (delivered["net_revenue"] - expected_rev).abs().max() < 1e-6
    assert (delivered["packaging_cost"] - pkg).abs().max() < 1e-6

    expected_cm = (
        delivered["net_revenue"]
        - delivered["rider_cost"]
        - delivered["packaging_cost"]
        - delivered["night_store_cost"]
    )
    assert (delivered["contribution_margin"] - expected_cm).abs().max() < 1e-6


def test_store_night_cost_fully_allocated():
    cs = load_cost_sheet()
    rate = float(cs["night_store_cost_per_store_per_night_inr"])
    sn = pd.read_parquet(PROCESSED_DATA_DIR / "store_nights.parquet")
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    expected_total = len(sn) * rate
    assert abs(sn["fixed_store_night_cost"].sum() - expected_total) < 1e-4
    # Because every launch store-night has >=10 orders, sum allocated on orders equals spine total
    night_sl = delivered.loc[delivered["since_launch"] & delivered["is_night"]]
    assert abs(night_sl["night_store_cost"].sum() - expected_total) < 1e-2


def test_experiment_user_counts_match_raw():
    exp_users = pd.read_parquet(PROCESSED_DATA_DIR / "experiment_user_level.parquet")
    assert len(exp_users) == 42000
    assert exp_users["customer_id"].is_unique
    assert set(exp_users["experiment_group"].unique()) == {"free_delivery", "control"}


def test_forecast_outputs_valid():
    eval_df = pd.read_csv(PROCESSED_DATA_DIR / "forecast_eval.csv")
    fc_df = pd.read_csv(PROCESSED_DATA_DIR / "forecast_next_4w.csv")
    assert len(eval_df) == 3
    assert eval_df["selected"].sum() == 1
    assert len(fc_df) == 28
    assert (fc_df["lower_95"] <= fc_df["forecast_orders"]).all()
    assert (fc_df["forecast_orders"] <= fc_df["upper_95"]).all()
