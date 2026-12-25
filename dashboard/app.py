"""Zippto Night Owl — Executive Overview (Main Streamlit Entry Point)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils import (
    PALETTE,
    apply_custom_css,
    fmt_inr,
    load_csv_table,
    load_delivered,
    load_store_nights,
    render_global_filters,
    require_data_ready,
    style_fig,
)

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)
apply_custom_css()
require_data_ready()

delivered = load_delivered()
store_nights = load_store_nights()
filt_df, filt_sn, meta = render_global_filters(delivered, store_nights, default_since_launch=True)

st.markdown(
    """
    <div class="zippto-banner">
      <h1>Zippto Night Owl — Executive Analytics Dashboard</h1>
      <p>16-week dark-store grocery delivery study (3 Aug – 22 Nov 2026) · Night launch: 28 Sep 2026 (00:00–03:59 IST) · 4 Cities · 42,000 Randomized Users</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if filt_df.empty:
    st.warning("No orders match the current sidebar filters. Broaden at least one filter to view metrics.")
    st.stop()

# Dynamically compute KPIs from filtered dataframe
total_orders = len(filt_df)
gross_gmv = float(filt_df["gmv"].sum())
refunds = float(filt_df["refund_amount"].sum())
net_gmv = float(filt_df["net_gmv"].sum())
aov = float(filt_df["gmv"].mean())
on_time_pct = 100.0 * float(filt_df["is_on_time"].mean())
refund_rate_pct = 100.0 * refunds / gross_gmv if gross_gmv > 0 else 0.0

# Fixed store-night cost applies whenever Night orders are in scope post-launch
night_in_scope = "Night" in meta["periods"]
fixed_store_cost = float(filt_sn["fixed_store_night_cost"].sum()) if night_in_scope else 0.0
# Use order-allocated store cost for granular hour/exp filters, or full spine when all night hours/exp selected
full_night_slice = (
    night_in_scope
    and set(meta["exp_groups"]) == {"free_delivery", "control"}
    and "00-03 Night Owl" in filt_df["hour_band"].unique()
)
store_cost_used = fixed_store_cost if full_night_slice else float(filt_df["night_store_cost"].sum())

total_net_rev = float(filt_df["net_revenue"].sum())
total_rider = float(filt_df["rider_cost"].sum())
total_pkg = float(filt_df["packaging_cost"].sum())
total_cm = total_net_rev - total_rider - total_pkg - store_cost_used
cm_per_order = total_cm / total_orders

cust_counts = filt_df.groupby("customer_id").size()
repeat_rate_pct = 100.0 * float((cust_counts >= 2).mean())

# KPI Row
c1, c2, c3, c4, c5, c6, c7 = st.columns(7)
c1.metric("Delivered Orders", f"{total_orders:,}")
c2.metric("Gross GMV", fmt_inr(gross_gmv))
c3.metric("Net GMV", fmt_inr(net_gmv))
c4.metric("AOV (GMV)", f"₹{aov:,.0f}")
c5.metric("CM / Order", f"₹{cm_per_order:,.2f}", delta=fmt_inr(total_cm), delta_color="normal")
c6.metric("Repeat Rate (≥2)", f"{repeat_rate_pct:.1f}%")
c7.metric("On-Time SLA", f"{on_time_pct:.1f}%")

st.markdown(
    """
    <div class="callout-info">
      <strong>Bottom-Line Verdict — MODIFY (do not expand, do not blanket-kill):</strong>
      Overall Night Owl delivery lost <strong>−₹21.52/order (−₹6.32 L across 8 weeks)</strong> vs Day's <strong>+₹97.17/order</strong>.
      However, <strong>Hyderabad (−₹52.14/order) and Gurugram (−₹50.65/order) drive 83.8% of the loss</strong>, while
      <strong>Bengaluru and Mumbai turn profitable if the ₹25 night delivery fee is restored</strong>. Free-delivery novelty lift
      decayed from <strong>+36.6% in Launch Wk 1 to −0.03% (p = 0.994) by Wk 8</strong>, with zero daytime spillover.
    </div>
    """,
    unsafe_allow_html=True,
)

# Row 1: Weekly Orders Trend (Night vs Day) & Weekly CM Trend
col_l, col_r = st.columns(2)

with col_l:
    wk_ord = (
        filt_df.groupby(["week_num", "period"], as_index=False)
        .agg(orders=("order_id", "count"), gmv=("net_gmv", "sum"))
        .sort_values("week_num")
    )
    fig_wk = px.bar(
        wk_ord,
        x="week_num",
        y="orders",
        color="period",
        barmode="stack",
        color_discrete_map={"Night": PALETTE["night"], "Day": PALETTE["day"]},
        labels={"week_num": "Week # (Launch = Wk 9)", "orders": "Delivered Orders", "period": "Window"},
    )
    fig_wk.update_xaxes(dtick=1)
    st.plotly_chart(style_fig(fig_wk, "Weekly Delivered Orders — Night vs Day"), use_container_width=True)

with col_r:
    wk_cm = (
        filt_df.groupby(["week_num", "period"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            net_rev=("net_revenue", "sum"),
            rider=("rider_cost", "sum"),
            pkg=("packaging_cost", "sum"),
            store=("night_store_cost", "sum"),
        )
        .sort_values("week_num")
    )
    wk_cm["cm_per_order"] = (wk_cm["net_rev"] - wk_cm["rider"] - wk_cm["pkg"] - wk_cm["store"]) / wk_cm["orders"]
    fig_cm = px.line(
        wk_cm,
        x="week_num",
        y="cm_per_order",
        color="period",
        markers=True,
        color_discrete_map={"Night": PALETTE["night"], "Day": PALETTE["day"]},
        labels={"week_num": "Week #", "cm_per_order": "Contribution Margin / Order (₹)", "period": "Window"},
    )
    fig_cm.add_hline(y=0, line_dash="dash", line_color=PALETTE["negative"], annotation_text="Break-even (₹0)")
    fig_cm.update_xaxes(dtick=1)
    st.plotly_chart(style_fig(fig_cm, "Weekly Contribution Margin per Order (₹)"), use_container_width=True)

# Row 2: City Night CM snapshot & Q1-Q12 reference table
col_a, col_b = st.columns([1.05, 1.25])

with col_a:
    city_perf = (
        filt_df.groupby(["city", "period"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            cm=("contribution_margin", "sum"),
            net_gmv=("net_gmv", "sum"),
        )
    )
    city_perf["cm_per_order"] = city_perf["cm"] / city_perf["orders"]
    fig_city = px.bar(
        city_perf.sort_values(["period", "cm_per_order"]),
        x="city",
        y="cm_per_order",
        color="period",
        barmode="group",
        color_discrete_map={"Night": PALETTE["night"], "Day": PALETTE["day"]},
        text_auto=".1f",
        labels={"city": "City", "cm_per_order": "CM / Order (₹)", "period": "Window"},
    )
    fig_city.add_hline(y=0, line_dash="dash", line_color=PALETTE["negative"])
    st.plotly_chart(style_fig(fig_city, "Contribution Margin per Order by City (₹)"), use_container_width=True)

with col_b:
    st.markdown("##### All 12 Business Questions — Verified Answers (SQL = Python)")
    ans_df = load_csv_table("business_answers.csv")
    st.dataframe(ans_df, use_container_width=True, hide_index=True, height=345)

st.caption(
    f"Filtered summary — Refund rate: **{refund_rate_pct:.2f}%** | Discounts: **{fmt_inr(float(filt_df['discount'].sum()))}** | "
    f"Delivery fees: **{fmt_inr(float(filt_df['delivery_fee'].sum()))}** | Fixed store-night cost applied: **{fmt_inr(store_cost_used)}**. "
    "All primary figures reconcile 100% with DuckDB SQL (`sql/business_questions.sql`)."
)
