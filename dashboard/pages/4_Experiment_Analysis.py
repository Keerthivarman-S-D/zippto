"""Page 4: Free-Delivery Experiment Analysis & Novelty Effects."""
from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils import PALETTE, apply_custom_css, load_csv_table, require_data_ready, style_fig

st.set_page_config(page_title="Experiment Analysis | Zippto Night Owl", page_icon="🧪", layout="wide")
apply_custom_css()
require_data_ready()

st.markdown(
    """
    <div class="zippto-banner">
      <h1>Free-Delivery Experiment &amp; Novelty Effect Analysis</h1>
      <p>Intention-to-Treat (ITT) across all 42,000 randomized users · 21,098 Free Delivery (₹0) vs 20,902 Control (₹25) · 8 Launch Weeks</p>
    </div>
    """,
    unsafe_allow_html=True,
)

summary_df = load_csv_table("experiment_summary.csv")
balance_df = load_csv_table("experiment_balance.csv")
weekly_df = load_csv_table("experiment_weekly.csv")
city_exp_df = load_csv_table("experiment_city.csv")
spillover_df = load_csv_table("spillover_analysis.csv")
spillover_strata = load_csv_table("spillover_strata.csv")

# Top headline KPIs
ord_row = summary_df.loc[summary_df["metric"] == "Night orders per assigned user (ITT)"].iloc[0]
conv_row = summary_df.loc[summary_df["metric"] == "Night conversion rate (%)"].iloc[0]
cm_user_row = summary_df.loc[summary_df["metric"] == "Night CM per assigned user (INR)"].iloc[0]
tot_cm_row = summary_df.loc[summary_df["metric"] == "Total CM per assigned user (Night+Day, INR)"].iloc[0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Night Orders / User (ITT)", f"{ord_row['free_delivery']:.4f}", f"+{ord_row['pct_lift']:.2f}% vs Control (p<0.001)")
c2.metric("Night Conversion Rate", f"{conv_row['free_delivery']:.2f}%", f"+{conv_row['pct_lift']:.2f}% (NOT sig, p={conv_row['p_value']:.3f})", delta_color="off")
c3.metric("Night CM / Assigned User", f"₹{cm_user_row['free_delivery']:.2f}", f"₹{cm_user_row['abs_diff']:.2f} vs Control (4.5× worse loss)", delta_color="inverse")
c4.metric("Total CM / User (Night+Day)", f"₹{tot_cm_row['free_delivery']:.2f}", f"{tot_cm_row['pct_lift']:.2f}% vs Control (p<0.001)", delta_color="inverse")

st.markdown(
    """
    <div class="callout-warn">
      <strong>Novelty Decay Finding:</strong> Free delivery drove a <strong>+36.6%</strong> night-order surge in Launch Week 1,
      but the lift decayed steadily to <strong>+7.5% in Week 7 (p = 0.062)</strong> and <strong>−0.03% in Week 8 (p = 0.994)</strong>!
      Meanwhile, the margin bleed remained <strong>−₹2.19 to −₹2.77 per user every single week</strong>.
    </div>
    """,
    unsafe_allow_html=True,
)

col_l, col_r = st.columns(2)
with col_l:
    fig_nov = go.Figure()
    fig_nov.add_trace(
        go.Scatter(
            x=weekly_df["launch_week"],
            y=weekly_df["free_orders_per_user"],
            mode="lines+markers",
            name="Free Delivery (₹0)",
            line=dict(color=PALETTE["treatment"], width=2.5),
        )
    )
    fig_nov.add_trace(
        go.Scatter(
            x=weekly_df["launch_week"],
            y=weekly_df["control_orders_per_user"],
            mode="lines+markers",
            name="Control (₹25)",
            line=dict(color=PALETTE["control"], width=2.5, dash="dash"),
        )
    )
    fig_nov.update_xaxes(dtick=1, title_text="Launch Week (1 = 28 Sep, 8 = 16 Nov)")
    fig_nov.update_yaxes(title_text="Night Orders / Assigned User")
    st.plotly_chart(style_fig(fig_nov, "Weekly Night Orders per Assigned User (Novelty Decay)"), use_container_width=True)

with col_r:
    fig_lift = go.Figure()
    fig_lift.add_trace(
        go.Bar(
            x=weekly_df["launch_week"],
            y=weekly_df["pct_lift"],
            marker_color=[PALETTE["positive"] if p < 0.05 else PALETTE["control"] for p in weekly_df["p_value_orders"]],
            text=[f"{v:+.1f}%<br>(p={p:.3f})" if p >= 0.001 else f"{v:+.1f}%<br>(p<0.001)" for v, p in zip(weekly_df["pct_lift"], weekly_df["p_value_orders"])],
            textposition="outside",
        )
    )
    fig_lift.add_hline(y=0, line_color=PALETTE["dark"], line_width=1)
    fig_lift.update_xaxes(dtick=1, title_text="Launch Week")
    fig_lift.update_yaxes(title_text="% Lift vs Control", range=[-6, 46])
    st.plotly_chart(style_fig(fig_lift, "Weekly Treatment Lift (%) — Gray Bars = Not Significant (p ≥ 0.05)"), use_container_width=True)

t1, t2, t3, t4 = st.tabs(["ITT Results & CIs", "Randomization Balance", "City Breakdown", "Daytime Spillover (Bonus A)"])

with t1:
    st.dataframe(summary_df, use_container_width=True, hide_index=True)
    st.caption(
        "Bootstrap 95% CIs (1,000 resamples) computed for skewed user-level outcomes alongside Welch's t-tests. "
        "Note: For negative baseline metrics (`Night CM per assigned user` and `Night CM per order`), a positive `pct_lift` "
        "(+354.6% / +295.8%) indicates a **larger loss**, not an improvement."
    )

with t2:
    st.dataframe(balance_df, use_container_width=True, hide_index=True)
    st.caption("Note: Account tenure shows a small statistical imbalance (253.6 vs 256.6 days, p=0.0088) due to N=42,000 power, representing only ~1.1% difference; pre-launch orders, GMV, CM, city mix, and SRM are all tightly balanced (p ≥ 0.34).")

with t3:
    fig_ce = px.bar(
        city_exp_df.melt(id_vars="city", value_vars=["free_cm_per_user", "control_cm_per_user"], var_name="Group", value_name="CM_per_User"),
        x="city",
        y="CM_per_User",
        color="Group",
        barmode="group",
        color_discrete_map={"free_cm_per_user": PALETTE["treatment"], "control_cm_per_user": PALETTE["positive"]},
        text_auto=".2f",
        labels={"CM_per_User": "Night CM per Assigned User (₹)", "city": "City"},
    )
    fig_ce.add_hline(y=0, line_dash="dash", line_color=PALETTE["dark"])
    st.plotly_chart(style_fig(fig_ce, "Night CM per Assigned User by City — Free vs Control"), use_container_width=True)
    st.dataframe(city_exp_df, use_container_width=True, hide_index=True)

with t4:
    st.markdown("**Does night ordering create daytime shopping habits?**")
    st.dataframe(spillover_df, use_container_width=True, hide_index=True)
    st.markdown("**Stratified DiD by Pre-Launch Order Frequency Band (Controls for Selection Bias):**")
    st.dataframe(spillover_strata, use_container_width=True, hide_index=True)
    st.markdown(
        """
        <div class="callout-ok">
          <strong>Conclusion:</strong> No statistically significant daytime spillover is detected under either the
          randomized ITT test (Δ = +0.039 day orders, p = 0.125) or any pre-launch frequency stratum. Night delivery
          cannot be justified as a daytime acquisition subsidy.
        </div>
        """,
        unsafe_allow_html=True,
    )
