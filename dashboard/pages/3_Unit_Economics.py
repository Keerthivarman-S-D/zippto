"""Page 3: Unit Economics & Profitability Waterfall."""
from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils import (
    PALETTE,
    apply_custom_css,
    fmt_inr,
    load_cost_params,
    load_csv_table,
    load_delivered,
    load_store_nights,
    render_global_filters,
    require_data_ready,
    style_fig,
)

st.set_page_config(page_title="Unit Economics | Zippto Night Owl", page_icon="💸", layout="wide")
apply_custom_css()
require_data_ready()

delivered = load_delivered()
store_nights = load_store_nights()
cost_params = load_cost_params()
filt_df, filt_sn, meta = render_global_filters(delivered, store_nights, default_since_launch=True)

st.markdown(
    """
    <div class="zippto-banner">
      <h1>Unit Economics &amp; Contribution Margin Model</h1>
      <p>Net Revenue = 22% × (GMV − Discount) + Delivery Fee · Packaging = ₹7/order · Rider = ₹34/₹42/₹58 by hour · Store-night = ₹2,300</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if filt_df.empty:
    st.warning("No orders match the current filters.")
    st.stop()

# Side-by-side Waterfall Charts (Night vs Day per order)
col1, col2 = st.columns(2)
for col, period in [(col1, "Night"), (col2, "Day")]:
    with col:
        sub = filt_df[filt_df["period"] == period]
        if sub.empty:
            st.info(f"No {period} orders in selection.")
            continue
        gm_rate = float(cost_params["gross_margin_on_goods"])
        goods_m = float((gm_rate * (sub["gmv"] - sub["discount"])).mean())
        del_fee = float(sub["delivery_fee"].mean())
        net_rev = goods_m + del_fee
        rider = float(sub["rider_cost"].mean())
        pkg = float(sub["packaging_cost"].mean())
        store = float(sub["night_store_cost"].mean()) if period == "Night" else 0.0
        cm = net_rev - rider - pkg - store

        fig = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=["relative", "relative", "total", "relative", "relative", "relative", "total"],
                x=[
                    "22% Goods<br>Margin",
                    "Delivery<br>Fee",
                    "Net<br>Revenue",
                    "Rider<br>Cost",
                    "Packaging<br>Cost",
                    "Night Store<br>Cost",
                    "Contribution<br>Margin",
                ],
                y=[goods_m, del_fee, 0, -rider, -pkg, -store, 0],
                text=[
                    f"₹{goods_m:.1f}",
                    f"+₹{del_fee:.1f}",
                    f"₹{net_rev:.1f}",
                    f"−₹{rider:.1f}",
                    f"−₹{pkg:.1f}",
                    f"−₹{store:.1f}",
                    f"₹{cm:.2f}",
                ],
                textposition="outside",
                connector={"line": {"color": "#CBD5E1"}},
                increasing={"marker": {"color": PALETTE["positive"]}},
                decreasing={"marker": {"color": PALETTE["negative"]}},
                totals={"marker": {"color": PALETTE["night"] if cm >= 0 else "#991B1B"}},
            )
        )
        st.plotly_chart(style_fig(fig, f"{period} Order Waterfall — ₹ per Delivered Order (n={len(sub):,})", height=400), use_container_width=True)

# Hourly Profitability Table & Chart
st.markdown("##### Hourly Contribution Margin & Cost Stack (IST)")
hr_df = (
    filt_df.groupby(["hour_ist", "period"], as_index=False)
    .agg(
        orders=("order_id", "count"),
        aov_gmv=("gmv", "mean"),
        net_rev_po=("net_revenue", "mean"),
        rider_po=("rider_cost", "mean"),
        pkg_po=("packaging_cost", "mean"),
        store_po=("night_store_cost", "mean"),
        cm_po=("contribution_margin", "mean"),
        total_cm=("contribution_margin", "sum"),
    )
    .sort_values("hour_ist")
)
fig_h = px.bar(
    hr_df,
    x="hour_ist",
    y="cm_po",
    color="period",
    color_discrete_map={"Night": PALETTE["night"], "Day": PALETTE["day"]},
    text_auto=".1f",
    labels={"hour_ist": "Hour of Day (IST)", "cm_po": "CM per Order (₹)", "period": "Window"},
)
fig_h.add_hline(y=0, line_dash="dash", line_color=PALETTE["negative"])
fig_h.update_xaxes(dtick=1)
st.plotly_chart(style_fig(fig_h, "Contribution Margin per Order by Hour (IST)"), use_container_width=True)

# Store-night cost & sensitivity tabs
t1, t2, t3 = st.tabs(["Hourly Table", "Night Fee Counterfactual Simulator", "Refund Sensitivities & Segments"])

with t1:
    st.dataframe(
        hr_df.style.format(
            {
                "orders": "{:,.0f}",
                "aov_gmv": "₹{:,.2f}",
                "net_rev_po": "₹{:,.2f}",
                "rider_po": "₹{:,.2f}",
                "pkg_po": "₹{:,.2f}",
                "store_po": "₹{:,.2f}",
                "cm_po": "₹{:,.2f}",
                "total_cm": "₹{:,.0f}",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

with t2:
    st.markdown("Simulate restoring night delivery fee & consolidating low-density night stores (based on actual 8-week data):")
    sc1, sc2, sc3 = st.columns(3)
    sim_fee = sc1.slider("Proposed Night Delivery Fee (₹)", 0, 50, 25, step=5)
    sim_hyd_stores = sc2.slider("Hyderabad Night Stores (actual: 4)", 0, 4, 2)
    sim_gur_stores = sc3.slider("Gurugram Night Stores (actual: 4)", 0, 4, 2)

    night_full = delivered[delivered["since_launch"] & delivered["is_night"]].copy()
    city_totals = night_full.groupby("city", as_index=False).agg(
        orders=("order_id", "count"),
        goods_margin=("gmv", lambda s: float((0.22 * s).sum())),
        disc_adj=("discount", lambda s: float((0.22 * s).sum())),
        rider=("rider_cost", "sum"),
        pkg=("packaging_cost", "sum"),
        actual_cm=("contribution_margin", "sum"),
    )
    store_counts = {"Bengaluru": 4, "Mumbai": 4, "Hyderabad": sim_hyd_stores, "Gurugram": sim_gur_stores}
    # Retention factor: shutting all stores retains 0%; cutting 4->2 retains ~85% demand
    def retention(s: int) -> float:
        return {4: 1.0, 3: 0.92, 2: 0.85, 1: 0.60, 0: 0.0}[s]

    sim_rows = []
    for r in city_totals.itertuples():
        ns = store_counts[r.city]
        ret = retention(ns)
        sim_orders = r.orders * ret
        sim_var_rev = (r.goods_margin - r.disc_adj) * ret + sim_orders * sim_fee
        sim_var_cost = (r.rider + r.pkg) * ret
        sim_fixed = ns * 56 * 2300.0
        sim_cm = sim_var_rev - sim_var_cost - sim_fixed
        sim_rows.append(
            {
                "City": r.city,
                "Night Stores": ns,
                "Assumed Demand Retention": f"{100*ret:.0f}%",
                "Est. Night Orders": int(round(sim_orders)),
                "Actual 8w CM (₹)": r.actual_cm,
                "Simulated 8w CM (₹)": sim_cm,
                "Delta (₹)": sim_cm - r.actual_cm,
            }
        )
    sim_df = __import__("pandas").DataFrame(sim_rows)
    st.metric(
        "Simulated 8-Week Total Night CM",
        fmt_inr(float(sim_df["Simulated 8w CM (₹)"].sum())),
        delta=f"{fmt_inr(float(sim_df['Delta (₹)'].sum()))} vs Actual (−₹6.32 L)",
    )
    st.dataframe(
        sim_df.style.format(
            {
                "Est. Night Orders": "{:,.0f}",
                "Actual 8w CM (₹)": "₹{:,.0f}",
                "Simulated 8w CM (₹)": "₹{:,.0f}",
                "Delta (₹)": "₹{:+,.0f}",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )
    st.caption("Illustrative scenario using post-novelty assumption (Week 8 showed −0.03% fee-waiver lift). Actual retention after store consolidation must be validated via pilot.")

with t3:
    nd_tbl = load_csv_table("unit_economics_night_day.csv")
    st.markdown("**Refund Accounting Sensitivity (per delivered order):**")
    st.dataframe(
        nd_tbl[["period", "cm_per_order", "cm_per_order_refund_gm_adj", "cm_per_order_full_refund_loss"]].rename(
            columns={
                "period": "Period",
                "cm_per_order": "Primary (cost_sheet.json)",
                "cm_per_order_refund_gm_adj": "Lost 22% Margin on Refunds",
                "cm_per_order_full_refund_loss": "Zippto Absorbs 100% Refund",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )
    st.markdown("**Night Control (₹25 fee) vs Free Delivery (₹0 fee):**")
    st.dataframe(load_csv_table("unit_economics_night_segments.csv"), use_container_width=True, hide_index=True)
