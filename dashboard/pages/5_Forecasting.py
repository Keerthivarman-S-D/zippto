"""Page 5: Four-Week Night Demand Forecasting (Bonus B)."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils import PALETTE, apply_custom_css, load_csv_table, require_data_ready, style_fig

st.set_page_config(page_title="Forecasting | Zippto Night Owl", page_icon="📈", layout="wide")
apply_custom_css()
require_data_ready()

st.markdown(
    """
    <div class="zippto-banner">
      <h1>Four-Week Night Demand Forecast (Bonus B)</h1>
      <p>Evaluated on a 14-day time-based holdout (Weeks 15–16) · Refit on all 56 launch nights to forecast Weeks 17–20</p>
    </div>
    """,
    unsafe_allow_html=True,
)

hist_df = load_csv_table("forecast_daily_history.csv")
eval_df = load_csv_table("forecast_eval.csv")
holdout_df = load_csv_table("forecast_holdout_preds.csv")
fc_df = load_csv_table("forecast_next_4w.csv")
weekly_fc = load_csv_table("forecast_next_4w_weekly.csv")

hist_df["date"] = pd.to_datetime(hist_df["date"])
holdout_df["date"] = pd.to_datetime(holdout_df["date"])
fc_df["date"] = pd.to_datetime(fc_df["date"])

best = eval_df.loc[eval_df["selected"]].iloc[0]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Selected Model", "Ridge (Trend + DoW)")
c2.metric("Holdout RMSE", f"{best['rmse']:.2f} ord/day")
c3.metric("Holdout MAPE", f"{best['mape_pct']:.2f}%")
c4.metric("4-Week Forecast Total", f"{int(weekly_fc['forecast_orders'].sum()):,}", f"95% PI: {int(weekly_fc['lower_95'].sum()):,}–{int(weekly_fc['upper_95'].sum()):,}")

# Main Forecast Chart
fig = go.Figure()
fig.add_trace(
    go.Scatter(
        x=hist_df["date"], y=hist_df["night_orders"],
        mode="lines+markers", name="Actual Daily Night Orders",
        line=dict(color=PALETTE["dark"], width=2),
        marker=dict(size=4),
    )
)
fig.add_trace(
    go.Scatter(
        x=pd.concat([fc_df["date"], fc_df["date"][::-1]]),
        y=pd.concat([fc_df["upper_95"], fc_df["lower_95"][::-1]]),
        fill="toself", fillcolor="rgba(79, 70, 229, 0.14)",
        line=dict(color="rgba(255,255,255,0)"),
        name="95% Prediction Interval",
    )
)
fig.add_trace(
    go.Scatter(
        x=pd.concat([fc_df["date"], fc_df["date"][::-1]]),
        y=pd.concat([fc_df["upper_80"], fc_df["lower_80"][::-1]]),
        fill="toself", fillcolor="rgba(79, 70, 229, 0.24)",
        line=dict(color="rgba(255,255,255,0)"),
        name="80% Prediction Interval",
    )
)
fig.add_trace(
    go.Scatter(
        x=fc_df["date"], y=fc_df["forecast_orders"],
        mode="lines+markers", name=f"Forecast ({best['model']})",
        line=dict(color=PALETTE["night"], width=2.5, dash="dash"),
        marker=dict(size=5),
    )
)
fig.update_yaxes(title_text="Daily Night Orders")
st.plotly_chart(style_fig(fig, "Historical Daily Night Orders & 28-Day Forecast (Weeks 17–20)", height=430), use_container_width=True)

col_l, col_r = st.columns(2)
with col_l:
    fig_h = go.Figure()
    fig_h.add_trace(go.Scatter(x=holdout_df["date"], y=holdout_df["night_orders"], mode="lines+markers", name="Actual", line=dict(color=PALETTE["dark"], width=2.5)))
    fig_h.add_trace(go.Scatter(x=holdout_df["date"], y=holdout_df["ridge_trend_dow"], mode="lines+markers", name="Ridge (Trend+DoW)", line=dict(color=PALETTE["night"], dash="dash")))
    fig_h.add_trace(go.Scatter(x=holdout_df["date"], y=holdout_df["holt_winters"], mode="lines", name="Holt-Winters (s=7)", line=dict(color=PALETTE["day"], dash="dot")))
    fig_h.add_trace(go.Scatter(x=holdout_df["date"], y=holdout_df["seasonal_naive"], mode="lines", name="Seasonal Naive (7d)", line=dict(color=PALETTE["control"], dash="dot")))
    st.plotly_chart(style_fig(fig_h, "14-Day Holdout Backtest (Actual vs Models)"), use_container_width=True)

with col_r:
    st.markdown("##### Model Evaluation (14-Day Time-Based Holdout)")
    st.dataframe(eval_df, use_container_width=True, hide_index=True)
    st.markdown("##### Next 4 Weeks Forecast Summary")
    st.dataframe(weekly_fc, use_container_width=True, hide_index=True)
    st.caption("Note: Weekly lower/upper 95% bounds sum daily PIs (conservative perfectly-correlated envelope). Under independent daily errors, the 28-day total 95% PI is approx. ±247 orders.")

st.markdown(
    """
    <div class="callout-info">
      <strong>Trend Insight:</strong> After the initial launch novelty spike fades, daily night demand exhibits a clear
      <strong>weekend peak (Fri–Sun)</strong> and a modest <strong>downward drift</strong> (−51 orders/week, from ~3,436 in Wk 17
      to ~3,282 in Wk 20). This assumes current promo/fee conditions persist; ending free delivery or closing stores will shift the level.
    </div>
    """,
    unsafe_allow_html=True,
)
