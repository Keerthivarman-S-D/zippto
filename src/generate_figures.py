"""Generate high-DPI static matplotlib charts for reports, README, and final PDF."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import FIGURES_DIR, PROCESSED_DATA_DIR, ensure_output_dirs

# Clean corporate styling
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

INDIGO = "#4F46E5"
SKY = "#0EA5E9"
EMERALD = "#10B981"
RED = "#EF4444"
AMBER = "#F59E0B"
SLATE = "#64748B"
DARK = "#0F172A"


def _save(fig: plt.Figure, name: str) -> Path:
    path = FIGURES_DIR / name
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def generate_all_figures() -> list[Path]:
    ensure_output_dirs()
    saved: list[Path] = []

    delivered = pd.read_parquet(PROCESSED_DATA_DIR / "delivered_orders.parquet")
    nd = pd.read_csv(PROCESSED_DATA_DIR / "unit_economics_night_day.csv")
    city_ue = pd.read_csv(PROCESSED_DATA_DIR / "unit_economics_city.csv")
    hourly = pd.read_csv(PROCESSED_DATA_DIR / "unit_economics_hourly.csv")
    be = pd.read_csv(PROCESSED_DATA_DIR / "unit_economics_breakeven.csv")
    weekly_exp = pd.read_csv(PROCESSED_DATA_DIR / "experiment_weekly.csv")
    city_exp = pd.read_csv(PROCESSED_DATA_DIR / "experiment_city.csv")
    fc_hist = pd.read_csv(PROCESSED_DATA_DIR / "forecast_daily_history.csv")
    fc_fut = pd.read_csv(PROCESSED_DATA_DIR / "forecast_next_4w.csv")
    diag = json.loads((PROCESSED_DATA_DIR / "cleaning_diagnostics.json").read_text(encoding="utf-8"))

    # 1. Night vs Day Unit Economics Bridge (side-by-side waterfall bars)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    for ax, period in zip(axes, ["Night", "Day"]):
        r = nd.loc[nd["period"] == period].iloc[0]
        labels = ["Goods\nMargin", "Delivery\nFee", "Rider\nCost", "Pkg\nCost", "Night\nStore", "CM /\nOrder"]
        vals = [r["goods_margin_per_order"], r["delivery_fee_per_order"], -r["rider_cost_per_order"],
                -r["packaging_cost_per_order"], -r["night_store_cost_per_order"], r["cm_per_order"]]
        bottoms = [0, vals[0], vals[0]+vals[1]+vals[2], vals[0]+vals[1]+vals[2]+vals[3],
                   vals[0]+vals[1]+vals[2]+vals[3]+vals[4], 0]
        heights = [abs(v) for v in vals]
        colors = [EMERALD, "#34D399", RED, "#F87171", "#DC2626", INDIGO if vals[-1] >= 0 else "#991B1B"]
        bars = ax.bar(labels, heights, bottom=[b if v >= 0 else b for b, v in zip(bottoms, vals)], color=colors, width=0.62)
        for i, v in enumerate(vals):
            if i == 5:
                ax.bar([labels[i]], [v], color=colors[i], width=0.62)
            lbl = f"₹{v:+.1f}" if (i in (1, 2, 3, 4) and abs(v) >= 0.05) else f"₹{abs(v):.1f}" if abs(v) < 0.05 else f"₹{v:.1f}"
            ax.text(i, max(bottoms[i] + heights[i], 0) + 3 if i < 5 else (v + 4 if v >= 0 else v - 10),
                    lbl, ha="center", va="bottom", fontsize=8.5, fontweight="bold")
        ax.axhline(0, color=DARK, linewidth=0.9)
        ax.set_title(f"{period} Order Unit Economics (₹/order)")
        ax.set_ylabel("INR (₹)")
        ax.set_ylim(-45, 165)
    saved.append(_save(fig, "01_unit_economics_bridge.png"))

    # 2. City Night CM per Order vs Day CM & Store-Night Density
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    nc = city_ue.loc[city_ue["period"] == "Night"].sort_values("cm_per_order")
    colors_c = [RED if v < -20 else AMBER for v in nc["cm_per_order"]]
    axes[0].barh(nc["city"], nc["cm_per_order"], color=colors_c, height=0.55)
    for i, r in enumerate(nc.itertuples()):
        axes[0].text(r.cm_per_order - 1.2, i, f"₹{r.cm_per_order:.2f}", va="center", ha="right", color=DARK, fontweight="bold", fontsize=8.8)
    axes[0].axvline(0, color=DARK, linewidth=1)
    axes[0].set_title("Night Contribution Margin / Order by City")
    axes[0].set_xlabel("CM per Night Order (₹)")
    axes[0].set_xlim(-67, 4)

    be_c = be.loc[be["city"] != "ALL CITIES (Night)"].sort_values("current_orders_per_store_night")
    x = np.arange(len(be_c))
    w = 0.36
    axes[1].bar(x - w/2, be_c["current_orders_per_store_night"], w, label="Actual Orders/Store-Night", color=INDIGO)
    axes[1].bar(x + w/2, be_c["breakeven_orders_per_store_night"], w, label="Break-even Orders/Store-Night", color=SLATE, alpha=0.75)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(be_c["city"])
    axes[1].set_title("Actual vs Break-even Orders per Store-Night")
    axes[1].set_ylabel("Orders / Store-Night")
    axes[1].set_ylim(0, 62)
    axes[1].legend(fontsize=8, loc="upper left", ncol=2, frameon=True)
    for i, r in enumerate(be_c.itertuples()):
        axes[1].text(i - w/2, r.current_orders_per_store_night + 1, f"{r.current_orders_per_store_night:.1f}", ha="center", fontsize=8, fontweight="bold")
        axes[1].text(i + w/2, r.breakeven_orders_per_store_night + 1, f"{r.breakeven_orders_per_store_night:.1f}", ha="center", fontsize=8)
    saved.append(_save(fig, "02_city_profitability_breakeven.png"))

    # 3. Hourly CM per order & Volume
    fig, ax1 = plt.subplots(figsize=(10.5, 4.2))
    bar_cols = [INDIGO if p == "Night" else SKY for p in hourly["period"]]
    ax1.bar(hourly["hour_ist"], hourly["cm_per_order"], color=bar_cols, width=0.72)
    ax1.axhline(0, color=RED, linestyle="--", linewidth=1)
    ax1.set_xticks(hourly["hour_ist"])
    ax1.set_xlabel("Hour of Day (IST)")
    ax1.set_ylabel("Contribution Margin / Order (₹)")
    ax1.set_title("Contribution Margin per Order by Hour (IST) — Post-Launch (Weeks 9–16)")
    ax1.set_ylim(-36, 112)
    for r in hourly.itertuples():
        if r.period == "Night":
            ax1.text(r.hour_ist, r.cm_per_order - 2.5, f"₹{r.cm_per_order:.0f}", ha="center", va="top", fontsize=8, color=RED, fontweight="bold")
    saved.append(_save(fig, "03_hourly_profitability.png"))

    # 4. Experiment Novelty Decay + Lift Bars
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    axes[0].plot(weekly_exp["launch_week"], weekly_exp["free_orders_per_user"], marker="o", linewidth=2.2, color=INDIGO, label="Free Delivery (₹0)")
    axes[0].plot(weekly_exp["launch_week"], weekly_exp["control_orders_per_user"], marker="s", linewidth=2.2, linestyle="--", color=SLATE, label="Control (₹25)")
    axes[0].set_title("Weekly Night Orders per Assigned User")
    axes[0].set_xlabel("Launch Week (1 = 28 Sep, 8 = 16 Nov)")
    axes[0].set_ylabel("Night Orders / User")
    axes[0].set_xticks(range(1, 9))
    axes[0].legend(fontsize=8.5)

    bar_c = [EMERALD if p < 0.05 else "#CBD5E1" for p in weekly_exp["p_value_orders"]]
    axes[1].bar(weekly_exp["launch_week"], weekly_exp["pct_lift"], color=bar_c, width=0.62)
    axes[1].axhline(0, color=DARK, linewidth=0.9)
    for r in weekly_exp.itertuples():
        tag = f"{r.pct_lift:+.2f}%" if abs(r.pct_lift) < 0.5 else f"{r.pct_lift:+.1f}%"
        axes[1].text(r.launch_week, max(r.pct_lift, 0) + 1.1, tag, ha="center", fontsize=8, fontweight="bold")
    axes[1].set_title("Treatment Lift (%) by Launch Week (Gray = n.s.)")
    axes[1].set_xlabel("Launch Week")
    axes[1].set_ylabel("Lift vs Control (%)")
    axes[1].set_xticks(range(1, 9))
    axes[1].set_ylim(-5, 44)
    saved.append(_save(fig, "04_experiment_novelty_decay.png"))

    # 5. Experiment Night CM per User by City
    fig, ax = plt.subplots(figsize=(9.5, 4.0))
    x = np.arange(len(city_exp))
    w = 0.36
    ax.bar(x - w/2, city_exp["control_cm_per_user"], w, color=EMERALD, label="Control (₹25 fee)")
    ax.bar(x + w/2, city_exp["free_cm_per_user"], w, color=RED, label="Free Delivery (₹0 fee)")
    ax.axhline(0, color=DARK, linewidth=1)
    for i, r in enumerate(city_exp.itertuples()):
        ax.text(i - w/2, r.control_cm_per_user + (1.5 if r.control_cm_per_user >= 0 else -3.5), f"₹{r.control_cm_per_user:+.1f}", ha="center", fontsize=8, fontweight="bold")
        ax.text(i + w/2, r.free_cm_per_user - 3.5, f"₹{r.free_cm_per_user:+.1f}", ha="center", fontsize=8, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(city_exp["city"])
    ax.set_ylabel("Night CM per Assigned User (₹)")
    ax.set_title("Night Contribution Margin per Assigned User — Bengaluru & Mumbai Positive at ₹25 Fee")
    ax.legend(fontsize=9)
    ax.set_ylim(-58, 16)
    saved.append(_save(fig, "05_experiment_city_cm.png"))

    # 6. Four-week night demand forecast
    fc_hist["date"] = pd.to_datetime(fc_hist["date"])
    fc_fut["date"] = pd.to_datetime(fc_fut["date"])
    fig, ax = plt.subplots(figsize=(10.5, 4.2))
    ax.plot(fc_hist["date"], fc_hist["night_orders"], color=DARK, linewidth=1.8, marker="o", markersize=3, label="Actual Daily Night Orders")
    ax.plot(fc_fut["date"], fc_fut["forecast_orders"], color=INDIGO, linewidth=2.2, linestyle="--", marker="o", markersize=3, label="Ridge Forecast (Trend + DoW)")
    ax.fill_between(fc_fut["date"], fc_fut["lower_95"], fc_fut["upper_95"], color=INDIGO, alpha=0.14, label="95% Prediction Interval")
    ax.fill_between(fc_fut["date"], fc_fut["lower_80"], fc_fut["upper_80"], color=INDIGO, alpha=0.25, label="80% Prediction Interval")
    ax.axvline(fc_hist["date"].max(), color=SLATE, linestyle=":", linewidth=1.2)
    ax.set_ylabel("Daily Night Orders")
    ax.set_title("Night Owl Demand History (Weeks 9–16) & 4-Week Forecast (Weeks 17–20)")
    ax.legend(fontsize=8.5, loc="upper right")
    fig.autofmt_xdate()
    saved.append(_save(fig, "06_night_demand_forecast.png"))

    # 7. Weekly order trend across all 16 weeks
    wk = delivered.groupby(["week_num", "period"], as_index=False).size().pivot(index="week_num", columns="period", values="size").fillna(0)
    fig, ax = plt.subplots(figsize=(10.5, 4.0))
    ax.bar(wk.index, wk["Day"], color=SKY, label="Day Orders (06:00–23:59 IST)")
    ax.bar(wk.index, wk["Night"], bottom=wk["Day"], color=INDIGO, label="Night Orders (00:00–03:59 IST)")
    ax.axvline(8.5, color=RED, linestyle="--", linewidth=1.4, label="Night Launch (28 Sep)")
    ax.set_xticks(range(1, 17))
    ax.set_xlabel("Week Number (1 = 3 Aug, 16 = 16 Nov)")
    ax.set_ylabel("Delivered Orders")
    ax.set_title("16-Week Delivered Order Volume — Day vs Night Owl")
    ax.legend(fontsize=8.5)
    saved.append(_save(fig, "07_weekly_orders_16w.png"))

    # 8. Data cleaning summary waterfall (compact)
    fig, ax = plt.subplots(figsize=(9.8, 3.9))
    stages = ["Raw Rows", "Duplicate\norder_id", "QA / Test\nOrders", "Cancelled\nOrders", "Refund Rows\n(linked)", "Clean\nDelivered"]
    vals = [diag["raw_row_count"], -diag["duplicate_rows_removed"], -diag["unique_test_removed"],
            -diag["cancelled_rows_clean"], -diag["refund_rows_clean"], diag["delivered_orders_clean"]]
    bots = [0, vals[0]+vals[1], vals[0]+vals[1]+vals[2], vals[0]+vals[1]+vals[2]+vals[3],
            vals[0]+vals[1]+vals[2]+vals[3]+vals[4], 0]
    cols = [SKY, AMBER, AMBER, AMBER, AMBER, EMERALD]
    for i in range(len(stages)):
        h = abs(vals[i])
        ax.bar(stages[i], h, bottom=bots[i], color=cols[i], width=0.6)
        ax.text(i, bots[i] + h + 6000, f"{vals[i]:+,}" if 0 < i < 5 else f"{vals[i]:,}", ha="center", fontsize=8.5, fontweight="bold")
    ax.set_ylim(0, 390000)
    ax.set_ylabel("Row Count")
    ax.set_title("Data Quality Waterfall: Raw CSV → Clean Delivered Orders")
    saved.append(_save(fig, "08_data_cleaning_waterfall.png"))

    print(f"Generated {len(saved)} figures in {FIGURES_DIR}")
    return saved


if __name__ == "__main__":
    generate_all_figures()
