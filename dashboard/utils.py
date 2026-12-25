"""Shared data loaders, global sidebar filters, and Plotly theme for Streamlit dashboard."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Tuple

import duckdb
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# Ensure project root is importable from dashboard/ and dashboard/pages/
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.bootstrap import DataStatus, ensure_data_ready
from src.config import DUCKDB_PATH, PROCESSED_DATA_DIR, load_cost_sheet

# Crisp executive BI color palette
PALETTE = {
    "night": "#4F46E5",       # Indigo
    "day": "#0EA5E9",         # Sky blue
    "positive": "#10B981",    # Emerald
    "negative": "#EF4444",    # Rose red
    "warning": "#F59E0B",     # Amber
    "neutral": "#64748B",     # Slate
    "control": "#94A3B8",     # Cool gray
    "treatment": "#6366F1",   # Bright indigo
    "dark": "#0F172A",
    "grid": "#E2E8F0",
    "cities": {
        "Bengaluru": "#4F46E5",
        "Mumbai": "#0EA5E9",
        "Gurugram": "#F59E0B",
        "Hyderabad": "#10B981",
    },
}


def apply_custom_css() -> None:
    """Inject refined BI card styling and spacing."""
    st.markdown(
        """
        <style>
        .block-container { padding-top: 1.4rem; padding-bottom: 2.2rem; max-width: 1400px; }
        div[data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 14px 16px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }
        div[data-testid="stMetricLabel"] { font-size: 0.78rem; color: #475569; font-weight: 600; text-transform: uppercase; letter-spacing: 0.03em; }
        div[data-testid="stMetricValue"] { font-size: 1.55rem; color: #0F172A; font-weight: 700; }
        .zippto-banner {
            background: linear-gradient(120deg, #0F172A 0%, #312E81 65%, #4F46E5 100%);
            color: white;
            padding: 20px 26px;
            border-radius: 14px;
            margin-bottom: 18px;
        }
        .zippto-banner h1 { margin: 0; font-size: 1.65rem; font-weight: 700; color: #FFFFFF; }
        .zippto-banner p { margin: 6px 0 0 0; font-size: 0.92rem; color: #E2E8F0; }
        .callout-warn {
            background: #FEF2F2; border-left: 4px solid #EF4444;
            padding: 12px 16px; border-radius: 8px; color: #7F1D1D; margin: 10px 0;
        }
        .callout-info {
            background: #EEF2FF; border-left: 4px solid #4F46E5;
            padding: 12px 16px; border-radius: 8px; color: #1E1B4B; margin: 10px 0;
        }
        .callout-ok {
            background: #ECFDF5; border-left: 4px solid #10B981;
            padding: 12px 16px; border-radius: 8px; color: #064E3B; margin: 10px 0;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_fig(fig: go.Figure, title: str = "", height: int = 380) -> go.Figure:
    """Apply consistent executive Plotly layout."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=PALETTE["dark"]), x=0.01),
        height=height,
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Inter, Segoe UI, sans-serif", color="#334155", size=12),
        margin=dict(l=40, r=24, t=48 if title else 24, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(gridcolor=PALETTE["grid"], zerolinecolor=PALETTE["grid"])
    fig.update_yaxes(gridcolor=PALETTE["grid"], zerolinecolor=PALETTE["grid"])
    return fig


def fmt_inr(val: float, decimals: int = 0) -> str:
    """Format INR currency cleanly with lakhs/crores or commas."""
    sign = "-" if val < 0 else ""
    a = abs(val)
    if a >= 1e7:
        return f"{sign}₹{a / 1e7:.2f} Cr"
    if a >= 1e5:
        return f"{sign}₹{a / 1e5:.2f} L"
    return f"{sign}₹{a:,.{decimals}f}"


@st.cache_resource(show_spinner="Initializing analytical datasets (runs once per deployment)...")
def _init_data_once() -> DataStatus:
    """Run data availability check / one-time build or private-storage fetch once per server."""
    try:
        secrets = st.secrets
    except Exception:
        secrets = None
    return ensure_data_ready(secrets=secrets)


def require_data_ready() -> DataStatus:
    """Unified startup guard called by every dashboard page before loading data.

    Displays an actionable Streamlit error and stops cleanly when required artifacts
    are unavailable — never fabricates data or returns dummy fallback numbers.
    """
    status = _init_data_once()
    if status.ready:
        return status

    st.error(f"**Dashboard data unavailable:** {status.message}")
    if status.error_detail:
        st.code(status.error_detail, language="text")

    if status.missing_processed:
        with st.expander(f"Missing processed files ({len(status.missing_processed)})", expanded=True):
            st.code("\n".join(status.missing_processed), language="text")

    if status.missing_raw:
        with st.expander(f"Missing raw files in dataset/ ({len(status.missing_raw)})"):
            st.code("\n".join(status.missing_raw), language="text")

    st.info(
        "**How to fix this:**\n"
        "- **Streamlit Community Cloud:** Add `ZIPPTO_PROCESSED_BUNDLE_URL` (recommended — fastest startup) "
        "or `ZIPPTO_DATASET_URL` in *App Settings → Secrets*, pointing to a permitted private storage archive "
        "(optionally with `ZIPPTO_DATA_AUTH_TOKEN`). Then click **Reboot app**.\n"
        "- **Local run:** Place the original v1.1 dataset inside `dataset/` and run "
        "`python -m src.run_pipeline` before launching `streamlit run dashboard/app.py`."
    )
    if st.button("Retry data check"):
        _init_data_once.clear()
        st.rerun()
    st.stop()


@st.cache_data(show_spinner=False)
def load_delivered() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    df["order_date"] = pd.to_datetime(df["order_date"])
    return df


@st.cache_data(show_spinner=False)
def load_store_nights() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED_DATA_DIR / "store_nights.parquet")
    df["order_date"] = pd.to_datetime(df["order_date"])
    return df


@st.cache_data(show_spinner=False)
def load_csv_table(filename: str) -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DATA_DIR / filename)


@st.cache_data(show_spinner=False)
def load_diagnostics() -> dict:
    return json.loads((PROCESSED_DATA_DIR / "cleaning_diagnostics.json").read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def load_cost_params() -> dict:
    return load_cost_sheet()


def render_global_filters(
    delivered: pd.DataFrame,
    store_nights: pd.DataFrame,
    default_since_launch: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Render consistent global sidebar filters and return filtered orders + store-nights."""
    st.sidebar.markdown("### Filters")

    scope = st.sidebar.radio(
        "Time Scope",
        ["Since Launch (Wk 9–16)", "All 16 Weeks (Wk 1–16)"],
        index=0 if default_since_launch else 1,
        help="Night delivery launched on 28 Sep 2026 (Week 9).",
    )
    scoped = delivered[delivered["since_launch"]] if scope.startswith("Since") else delivered

    all_cities = sorted(delivered["city"].unique().tolist())
    sel_cities = st.sidebar.multiselect("City", all_cities, default=all_cities)

    all_weeks = sorted(scoped["week_num"].unique().tolist())
    sel_weeks = st.sidebar.multiselect(
        "Week #", all_weeks, default=all_weeks, format_func=lambda w: f"Wk {w}"
    )

    min_d = scoped["order_date"].min().date()
    max_d = scoped["order_date"].max().date()
    date_range = st.sidebar.date_input("Date Range (IST)", value=(min_d, max_d), min_value=min_d, max_value=max_d)
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_d, end_d = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
    else:
        start_d, end_d = pd.Timestamp(min_d), pd.Timestamp(max_d)

    all_bands = [
        "00-03 Night Owl",
        "06-11 Morning",
        "12-17 Afternoon",
        "18-21 Evening Peak",
        "22-23 Late Evening",
    ]
    avail_bands = [b for b in all_bands if b in scoped["hour_band"].unique()]
    sel_bands = st.sidebar.multiselect("Hour Band", avail_bands, default=avail_bands)

    sel_period = st.sidebar.multiselect("Night / Day", ["Night", "Day"], default=["Night", "Day"])
    sel_exp = st.sidebar.multiselect(
        "Experiment Group",
        ["free_delivery", "control"],
        default=["free_delivery", "control"],
    )

    mask = (
        scoped["city"].isin(sel_cities)
        & scoped["week_num"].isin(sel_weeks)
        & (scoped["order_date"] >= start_d)
        & (scoped["order_date"] <= end_d)
        & scoped["hour_band"].isin(sel_bands)
        & scoped["period"].isin(sel_period)
        & scoped["experiment_group"].isin(sel_exp)
    )
    filt_df = scoped.loc[mask].copy()

    sn_mask = (
        store_nights["city"].isin(sel_cities)
        & store_nights["week_num"].isin(sel_weeks)
        & (store_nights["order_date"] >= start_d)
        & (store_nights["order_date"] <= end_d)
    )
    filt_sn = store_nights.loc[sn_mask].copy()

    st.sidebar.markdown("---")
    st.sidebar.caption(
        f"Showing **{len(filt_df):,}** delivered orders across "
        f"**{len(sel_cities)}** cities ({start_d.date()} → {end_d.date()})."
    )
    meta = {
        "scope": scope,
        "cities": sel_cities,
        "weeks": sel_weeks,
        "date_range": (start_d.date(), end_d.date()),
        "periods": sel_period,
        "exp_groups": sel_exp,
    }
    return filt_df, filt_sn, meta


def query_duckdb(sql: str) -> pd.DataFrame:
    """Execute a read-only SELECT query against the DuckDB warehouse."""
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        return con.execute(sql).df()
    finally:
        con.close()
