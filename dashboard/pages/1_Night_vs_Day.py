"""Page 1: Night vs Day Comparison."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils import (
    PALETTE,
    apply_custom_css,
    fmt_inr,
    load_delivered,
    load_store_nights,
    render_global_filters,
    require_data_ready,
    style_fig,
)

st.set_page_config(page_title="Night vs Day | Zippto Night Owl", page_icon="🌙", layout="wide")
apply_custom_css()
require_data_ready()

delivered = load_delivered()
store_nights = load_store_nights()
filt_df, filt_sn, meta = render_global_filters(delivered, store_nights, default_since_launch=True)

st.markdown(
    """
    <div class="zippto-banner">
      <h1>Night vs Day Operational &amp; Financial Comparison</h1>
      <p>Night = 00:00–03:59 IST · Day = all other operating hours (06:00–23:59 IST)</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if filt_df.empty:
    st.warning("No orders match the current filters.")
    st.stop()

# Compute summary per period dynamically
rows = []
for p in ["Night", "Day"]:
    sub = filt_df[filt_df["period"] == p]
    if sub.empty:
        continue
    n = len(sub)
    fixed_sc = float(sub["night_store_cost"].sum()) if p == "Night" else 0.0
    net_rev = float(sub["net_revenue"].sum())
    rider = float(sub["rider_cost"].sum())
    pkg = float(sub["packaging_cost"].sum())
    cm = net_rev - rider - pkg - fixed_sc
    gmv = float(sub["gmv"].sum())
    ref = float(sub["refund_amount"].sum())
    cust = sub.groupby("customer_id").size()
    rows.append(
        {
            "Period": p,
            "Orders": n,
            "Share (%)": 100.0 * n / len(filt_df),
            "Gross GMV": gmv,
            "Refunds": ref,
            "Net GMV": gmv - ref,
            "AOV (₹)": gmv / n,
            "Discount / Ord (₹)": float(sub["discount"].mean()),
            "Delivery Fee / Ord (₹)": float(sub["delivery_fee"].mean()),
            "Net Rev / Ord (₹)": net_rev / n,
            "Rider Cost / Ord (₹)": rider / n,
            "Store Cost / Ord (₹)": fixed_sc / n,
            "CM / Order (₹)": cm / n,
            "Total CM": cm,
            "Refund Rate (%)": 100.0 * ref / gmv,
            "On-Time (%)": 100.0 * float(sub["is_on_time"].mean()),
            "Avg Delivery (min)": float(sub["delivered_minutes"].mean()),
            "Repeat Rate (%)": 100.0 * float((cust >= 2).mean()),
        }
    )
comp_df = pd.DataFrame(rows)

# Side-by-side KPI comparison cards
if len(comp_df) == 2:
    n_row = comp_df.set_index("Period").loc["Night"]
    d_row = comp_df.set_index("Period").loc["Day"]
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Night Order Share", f"{n_row['Share (%)']:.2f}%", f"{int(n_row['Orders']):,} orders")
    c2.metric("AOV Gap (Night − Day)", f"₹{n_row['AOV (₹)'] - d_row['AOV (₹)']:+.0f}", f"Night ₹{n_row['AOV (₹)']:.0f} vs ₹{d_row['AOV (₹)']:.0f}")
    c3.metric("On-Time SLA (Night)", f"{n_row['On-Time (%)']:.1f}%", f"{n_row['On-Time (%)'] - d_row['On-Time (%)']:+.1f} pp vs Day")
    c4.metric("Refund Rate (Night)", f"{n_row['Refund Rate (%)']:.2f}%", f"{n_row['Refund Rate (%)'] - d_row['Refund Rate (%)']:+.2f} pp vs Day", delta_color="inverse")
    c5.metric("CM / Order (Night)", f"₹{n_row['CM / Order (₹)']:.2f}", f"₹{n_row['CM / Order (₹)'] - d_row['CM / Order (₹)']:+.2f} vs Day")
    c6.metric("Night Repeat Rate", f"{n_row['Repeat Rate (%)']:.1f}%", f"vs Day {d_row['Repeat Rate (%)']:.1f}%")

st.markdown("##### Complete Comparison Table")
st.dataframe(
    comp_df.style.format(
        {
            "Orders": "{:,.0f}",
            "Share (%)": "{:.2f}%",
            "Gross GMV": "₹{:,.0f}",
            "Refunds": "₹{:,.0f}",
            "Net GMV": "₹{:,.0f}",
            "AOV (₹)": "₹{:,.2f}",
            "Discount / Ord (₹)": "₹{:,.2f}",
            "Delivery Fee / Ord (₹)": "₹{:,.2f}",
            "Net Rev / Ord (₹)": "₹{:,.2f}",
            "Rider Cost / Ord (₹)": "₹{:,.2f}",
            "Store Cost / Ord (₹)": "₹{:,.2f}",
            "CM / Order (₹)": "₹{:,.2f}",
            "Total CM": "₹{:,.0f}",
            "Refund Rate (%)": "{:.2f}%",
            "On-Time (%)": "{:.2f}%",
            "Avg Delivery (min)": "{:.2f}",
            "Repeat Rate (%)": "{:.2f}%",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

# Visual comparisons
col1, col2 = st.columns(2)
with col1:
    fig_aov = px.histogram(
        filt_df.sample(min(len(filt_df), 25000), random_state=42),
        x="gmv",
        color="period",
        barmode="overlay",
        histnorm="percent",
        nbins=50,
        opacity=0.6,
        color_discrete_map={"Night": PALETTE["night"], "Day": PALETTE["day"]},
        labels={"gmv": "Order GMV (₹)", "period": "Window"},
    )
    fig_aov.update_xaxes(range=[0, 1800])
    st.plotly_chart(style_fig(fig_aov, "Order Value Distribution (% of orders)"), use_container_width=True)

with col2:
    metric_df = comp_df.melt(
        id_vars="Period",
        value_vars=["On-Time (%)", "Refund Rate (%)", "Repeat Rate (%)"],
        var_name="Metric",
        value_name="Value",
    )
    fig_m = px.bar(
        metric_df,
        x="Metric",
        y="Value",
        color="Period",
        barmode="group",
        text_auto=".1f",
        color_discrete_map={"Night": PALETTE["night"], "Day": PALETTE["day"]},
        labels={"Value": "Percentage (%)"},
    )
    st.plotly_chart(style_fig(fig_m, "Operational & Quality KPIs — Night vs Day"), use_container_width=True)

col3, col4 = st.columns(2)
with col3:
    hr_ord = filt_df.groupby(["hour_ist", "period"], as_index=False).agg(orders=("order_id", "count"))
    fig_hr = px.bar(
        hr_ord,
        x="hour_ist",
        y="orders",
        color="period",
        color_discrete_map={"Night": PALETTE["night"], "Day": PALETTE["day"]},
        labels={"hour_ist": "Hour of Day (IST)", "orders": "Delivered Orders", "period": "Window"},
    )
    fig_hr.update_xaxes(dtick=1)
    st.plotly_chart(style_fig(fig_hr, "Order Volume by Hour of Day (IST)"), use_container_width=True)

with col4:
    sla_hr = filt_df.groupby(["hour_ist", "period"], as_index=False).agg(
        on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
        avg_min=("delivered_minutes", "mean"),
    )
    fig_sla = px.line(
        sla_hr,
        x="hour_ist",
        y="on_time_pct",
        color="period",
        markers=True,
        color_discrete_map={"Night": PALETTE["night"], "Day": PALETTE["day"]},
        labels={"hour_ist": "Hour of Day (IST)", "on_time_pct": "On-Time SLA (%)", "period": "Window"},
    )
    fig_sla.update_xaxes(dtick=1)
    st.plotly_chart(style_fig(fig_sla, "On-Time Delivery % by Hour (IST) — Night Promises 15m vs Day 10m"), use_container_width=True)

st.markdown(
    """
    <div class="callout-info">
      <strong>Nuance on On-Time SLA:</strong> Night looks faster on SLA (<strong>80.3% vs 66.6%</strong>) largely because
      Zippto sets a <strong>15-minute promise at night vs 10 minutes during the day</strong> — actual average delivery time
      is <strong>longer</strong> at night (12.5 min vs 9.1 min day).
    </div>
    """,
    unsafe_allow_html=True,
)
