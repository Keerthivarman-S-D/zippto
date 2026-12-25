"""Read-only ingestion utilities for the raw Zippto Night Owl dataset."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict

import pandas as pd

from src.config import EXPECTED_RAW_FILES, RAW_DATA_DIR, load_cost_sheet


@dataclass(frozen=True)
class RawDataset:
    """Container for all unmodified raw tables loaded from zippto/dataset/."""

    orders: pd.DataFrame
    customers: pd.DataFrame
    stores: pd.DataFrame
    riders: pd.DataFrame
    experiment_assignment: pd.DataFrame
    cost_rider_by_hour: pd.DataFrame
    cost_sheet: Dict[str, float | str]


def verify_raw_files(raw_dir: Path = RAW_DATA_DIR) -> None:
    """Verify every expected raw dataset file exists without modifying any file."""
    missing = [name for name in EXPECTED_RAW_FILES if not (raw_dir / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f"Missing required dataset files in {raw_dir}: {', '.join(missing)}"
        )


def load_raw_dataset(raw_dir: Path = RAW_DATA_DIR) -> RawDataset:
    """Load all raw CSV and JSON files read-only into pandas DataFrames."""
    verify_raw_files(raw_dir)

    orders = pd.read_csv(
        raw_dir / "orders.csv",
        dtype={
            "order_id": "string",
            "customer_id": "string",
            "store_id": "string",
            "rider_id": "string",
            "city": "string",
            "created_at": "string",
            "source_system": "string",
            "status": "string",
            "promo_code": "string",
            "is_test": "boolean",
        },
        keep_default_na=True,
    )
    customers = pd.read_csv(
        raw_dir / "customers.csv",
        dtype={"customer_id": "string", "city": "string", "signup_date": "string"},
    )
    stores = pd.read_csv(
        raw_dir / "stores.csv",
        dtype={"store_id": "string", "city": "string", "night_enabled": "boolean"},
    )
    riders = pd.read_csv(
        raw_dir / "riders.csv",
        dtype={"rider_id": "string", "city": "string"},
    )
    experiment_assignment = pd.read_csv(
        raw_dir / "experiment_assignment.csv",
        dtype={
            "customer_id": "string",
            "experiment_group": "string",
            "assigned_at": "string",
        },
    )
    cost_rider_by_hour = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")
    cost_sheet = load_cost_sheet()

    return RawDataset(
        orders=orders,
        customers=customers,
        stores=stores,
        riders=riders,
        experiment_assignment=experiment_assignment,
        cost_rider_by_hour=cost_rider_by_hour,
        cost_sheet=cost_sheet,
    )
