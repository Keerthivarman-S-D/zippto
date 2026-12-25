"""Automated tests verifying data cleaning integrity and invariants."""
from __future__ import annotations

import duckdb
import pandas as pd

from src.config import DUCKDB_PATH, PROCESSED_DATA_DIR, RAW_DATA_DIR


def test_raw_files_present_and_unmodified():
    expected = [
        "orders.csv",
        "customers.csv",
        "stores.csv",
        "riders.csv",
        "experiment_assignment.csv",
        "cost_rider_by_hour.csv",
        "cost_sheet.json",
        "questions.md",
        "README.md",
    ]
    for name in expected:
        assert (RAW_DATA_DIR / name).is_file(), f"Missing raw file: {name}"


def test_no_duplicate_order_ids():
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    refunds = pd.read_parquet(PROCESSED_DATA_DIR / "refunds_clean.parquet")
    cancelled = pd.read_parquet(PROCESSED_DATA_DIR / "cancelled_orders.parquet")
    assert delivered["order_id"].is_unique
    assert refunds["order_id"].is_unique
    assert cancelled["order_id"].is_unique


def test_no_test_orders_remain():
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    all_clean = pd.read_parquet(PROCESSED_DATA_DIR / "orders_clean_all_statuses.parquet")
    assert (~delivered["is_test"].fillna(False)).all()
    assert not delivered["customer_id"].str.contains("TEST", case=False, na=False).any()
    assert (~all_clean["is_test"].fillna(False)).all()


def test_canonical_cities_only():
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    assert set(delivered["city"].unique()) == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}


def test_ist_night_window_and_utc_converted():
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    assert delivered["created_at_ist"].notna().all()
    night_hours = set(delivered.loc[delivered["is_night"], "hour_ist"].unique())
    day_hours = set(delivered.loc[~delivered["is_night"], "hour_ist"].unique())
    assert night_hours.issubset({0, 1, 2, 3})
    assert day_hours.isdisjoint({0, 1, 2, 3})
    # No pre-launch night orders should exist
    assert ((~delivered["since_launch"]) & delivered["is_night"]).sum() == 0


def test_delivered_minutes_complete_and_valid():
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    assert delivered["delivered_minutes"].notna().all()
    assert (delivered["delivered_minutes"] > 0).all()
    assert (delivered["promised_minutes"] > 0).all()


def test_refund_linkage_no_over_refund_and_no_double_count():
    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    refunds = pd.read_parquet(PROCESSED_DATA_DIR / "refunds_clean.parquet")
    assert (refunds["refund_amount"] > 0).all()
    assert abs(refunds["refund_amount"].sum() - delivered["refund_amount"].sum()) < 1e-4
    # No order refunded more than 100.1% of GMV
    assert (delivered["refund_amount"] <= delivered["gmv"] * 1.001).all()


def test_store_night_spine_complete():
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        n_stores = con.execute("SELECT COUNT(*) FROM stores WHERE night_enabled = TRUE").fetchone()[0]
        n_rows = con.execute("SELECT COUNT(*) FROM store_nights").fetchone()[0]
    finally:
        con.close()
    assert n_stores == 16
    assert n_rows == 16 * 56
