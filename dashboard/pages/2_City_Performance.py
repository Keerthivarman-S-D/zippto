"""Page 2: City Performance & Rankings."""
from __future__ import annotations

import plotly.express as px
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

st.set_page_config(page_title="City Performance | Zippto Night Owl", page_icon="🏙️", layout="wide")
apply_custom_css()
require_data_ready()

delivered = load_delivered()
store_nights = load_store_nights()
filt_df, filt_sn, meta = render_global_filters(delivered, store_nights, default_since_launch=True)

st.markdown(
    """
    <div class="zippto-banner">
      <h1>City Performance &amp; Night Store Density</h1>
      <p>4 cities × 7 dark stores (4 night-enabled, 3 day-only per city) · Comparing volume, Net GMV, refunds, and profitability</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if filt_df.empty:
    st.warning("No orders match the current filters.")
    st.stop()

# City ranking table
city_agg = (
    filt_df.groupby("city", as_index=False)
    .agg(
        orders=("order_id", "count"),
        night_orders=("is_night", "sum"),
        gross_gmv=("gmv", "sum"),
        refunds=("refund_amount", "sum"),
        net_gmv=("net_gmv", "sum"),
        aov=("gmv", "mean"),
        on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
        total_cm=("contribution_margin", "sum"),
    )
    .sort_values("net_gmv", ascending=False)
    .reset_index(drop=True)
)
city_agg["rank"] = range(1, len(city_agg) + 1)
city_agg["night_share_pct"] = 100.0 * city_agg["night_orders"] / city_agg["orders"]
city_agg["refund_rate_pct"] = 100.0 * city_agg["refunds"] / city_agg["gross_gmv"]
city_agg["cm_per_order"] = city_agg["total_cm"] / city_agg["orders"]

st.markdown("##### City Rankings (Filtered Scope)")
st.dataframe(
    city_agg[
        ["rank", "city", "orders", "night_orders", "night_share_pct", "gross_gmv", "refunds", "net_gmv", "aov", "refund_rate_pct", "on_time_pct", "cm_per_order", "total_cm"]
    ].style.format(
        {
            "orders": "{:,.0f}",
            "night_orders": "{:,.0f}",
            "night_share_pct": "{:.2f}%",
            "gross_gmv": "₹{:,.0f}",
            "refunds": "₹{:,.0f}",
            "net_gmv": "₹{:,.0f}",
            "aov": "₹{:,.2f}",
            "refund_rate_pct": "{:.2f}%",
            "on_time_pct": "{:.2f}%",
            "cm_per_order": "₹{:,.2f}",
            "total_cm": "₹{:,.0f}",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

c1, c2 = st.columns(2)
with c1:
    fig_gmv = px.bar(
        city_agg,
        x="city",
        y="net_gmv",
        color="city",
        color_discrete_map=PALETTE["cities"],
        text=[fmt_inr(v) for v in city_agg["net_gmv"]],
        labels={"city": "City", "net_gmv": "Net GMV (₹)"},
    )
    fig_gmv.update_layout(showlegend=False)
    st.plotly_chart(style_fig(fig_gmv, "Net GMV by City (GMV − Refunds)"), use_container_width=True)

with c2:
    night_only = filt_df[filt_df["is_night"]]
    if not night_only.empty:
        nc = (
            night_only.groupby("city", as_index=False)
            .agg(night_orders=("order_id", "count"), cm=("contribution_margin", "sum"))
        )
        nc["cm_per_order"] = nc["cm"] / nc["night_orders"]
        nc = nc.sort_values("cm_per_order")
        fig_ncm = px.bar(
            nc,
            x="city",
            y="cm_per_order",
            color="cm_per_order",
            color_continuous_scale=["#EF4444", "#F59E0B", "#10B981"],
            text_auto=".2f",
            labels={"city": "City", "cm_per_order": "CM per Night Order (₹)"},
        )
        fig_ncm.add_hline(y=0, line_dash="dash", line_color=PALETTE["dark"])
        fig_ncm.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style_fig(fig_ncm, "Contribution Margin per Night Order by City (₹)"), use_container_width=True)
    else:
        st.info("No Night orders in the current filter selection.")

c3, c4 = st.columns(2)
with c3:
    # Store-night order density vs break-even
    sn_city = filt_sn.groupby("city", as_index=False).agg(
        store_nights=("order_date", "count"),
        night_orders=("night_orders", "sum"),
    )
    if not sn_city.empty and (sn_city["store_nights"] > 0).all():
        sn_city["orders_per_store_night"] = sn_city["night_orders"] / sn_city["store_nights"]
        fig_den = px.bar(
            sn_city.sort_values("orders_per_store_night", ascending=False),
            x="city",
            y="orders_per_store_night",
            color="city",
            color_discrete_map=PALETTE["cities"],
            text_auto=".1f",
            labels={"city": "City", "orders_per_store_night": "Avg Orders / Store-Night"},
        )
        fig_den.add_hline(y=47.2, line_dash="dash", line_color=PALETTE["negative"], annotation_text="Blended Break-even (~47.2)")
        fig_den.update_layout(showlegend=False)
        st.plotly_chart(style_fig(fig_den, "Night Order Density per Store-Night vs Break-even"), use_container_width=True)

with c4:
    # Night orders by store
    if not night_only.empty:
        st_ord = (
            night_only.groupby(["store_id", "city"], as_index=False)
            .agg(orders=("order_id", "count"), cm=("contribution_margin", "sum"))
            .sort_values("orders", ascending=False)
        )
        fig_st = px.bar(
            st_ord,
            x="store_id",
            y="orders",
            color="city",
            color_discrete_map=PALETTE["cities"],
            labels={"store_id": "Dark Store ID", "orders": "Night Orders", "city": "City"},
        )
        st.plotly_chart(style_fig(fig_st, "Night Order Volume across 16 Night-Enabled Dark Stores"), use_container_width=True)

st.markdown("##### Break-even & Store-Night Economics by City (Full 8-Week Launch Reference)")
be_df = load_csv_table("unit_economics_breakeven.csv")
st.dataframe(be_df, use_container_width=True, hide_index=True)

st.markdown(
    """
    <div class="callout-warn">
      <strong>Two-Speed Portfolio:</strong> Bengaluru (45.0 orders/store-night, −₹1.77/order) and Mumbai (40.1, −₹9.41/order)
      are near break-even and flip positive with ₹25 fee restoration. Hyderabad (22.6, <strong>−₹52.14/order</strong>) and
      Gurugram (23.4, <strong>−₹50.65/order</strong>) require &gt;100% more orders per store-night to break even and drive
      <strong>83.8% (−₹5.29 L)</strong> of total night losses.
    </div>
    """,
    unsafe_allow_html=True,
)
