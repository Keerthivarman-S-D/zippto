"""Project configuration, relative paths, and cost-sheet constants."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

# Resolve project root relative to this file so scripts work on any machine.
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
RAW_DATA_DIR: Path = PROJECT_ROOT / "dataset"
PROCESSED_DATA_DIR: Path = PROJECT_ROOT / "data" / "processed"
SQL_DIR: Path = PROJECT_ROOT / "sql"
REPORTS_DIR: Path = PROJECT_ROOT / "reports"
FIGURES_DIR: Path = REPORTS_DIR / "figures"
DUCKDB_PATH: Path = PROCESSED_DATA_DIR / "zippto.duckdb"

# Business calendar definitions (all timestamps in IST, Asia/Kolkata, UTC+05:30).
DATA_START_DATE: str = "2026-08-03"       # Week 1 Monday
LAUNCH_TIMESTAMP_IST: str = "2026-09-28 00:00:00"  # Week 9 Monday 00:00 IST
LAUNCH_START_DATE: str = "2026-09-28"
DATA_END_DATE: str = "2026-11-22"         # Week 16 Sunday (16 full weeks = 112 days)
TOTAL_WEEKS: int = 16
LAUNCH_WEEKS: int = 8                     # Weeks 9..16 (56 nights)

# Night window: 00:00:00 <= time_ist < 04:00:00 (hours 0, 1, 2, 3)
NIGHT_HOURS = (0, 1, 2, 3)

# Canonical city mapping for inconsistent spellings, casing, and whitespace.
CITY_CANONICAL_MAP: Dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

EXPECTED_RAW_FILES = [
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


def load_cost_sheet() -> Dict[str, float | str]:
    """Read cost_sheet.json from the raw dataset directory (read-only)."""
    cost_path = RAW_DATA_DIR / "cost_sheet.json"
    with cost_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def ensure_output_dirs() -> None:
    """Create processed data and report output directories if missing."""
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
