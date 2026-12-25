"""Page 7: Ask the Data — Validated SQL Natural-Language Query Interface (Bonus C)."""
from __future__ import annotations

import re

import streamlit as st

from utils import apply_custom_css, query_duckdb, require_data_ready

st.set_page_config(page_title="Ask the Data | Zippto Night Owl", page_icon="💬", layout="wide")
apply_custom_css()
require_data_ready()

st.markdown(
    """
    <div class="zippto-banner">
      <h1>Ask the Data — Validated DuckDB SQL Assistant (Bonus C)</h1>
      <p>Zero hallucinated numbers: every answer executes a real SQL query against <code>data/processed/zippto.duckdb</code> and displays the SQL + results.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Curated, verified natural-language intent library mapping to safe read-only SQL
INTENTS = [
    {
        "title": "Which city is losing the most money at night?",
        "keywords": ["worst city", "losing", "most negative", "city profit", "city loss", "hyderabad", "gurugram"],
        "sql": """
SELECT o.city,
       COUNT(*) AS night_orders,
       ROUND(SUM(o.net_revenue) / COUNT(*), 2) AS net_rev_per_order,
       ROUND(s.fixed_cost / COUNT(*), 2) AS store_cost_per_order,
       ROUND((SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost) - s.fixed_cost) / COUNT(*), 2) AS cm_per_night_order,
       ROUND(SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost) - s.fixed_cost, 2) AS total_night_cm
FROM delivered_orders o
JOIN (SELECT city, SUM(fixed_store_night_cost) AS fixed_cost FROM store_nights GROUP BY city) s
  ON o.city = s.city
WHERE o.since_launch = TRUE AND o.is_night = TRUE
GROUP BY o.city, s.fixed_cost
ORDER BY cm_per_night_order ASC;
""".strip(),
        "explain": "Ranks the four cities from most negative to least negative night contribution margin per order, including all 224 store-nights per city (₹5.15 L fixed cost each).",
    },
    {
        "title": "Compare free delivery vs control experiment results",
        "keywords": ["experiment", "free delivery", "control", "lift", "a/b", "test"],
        "sql": """
WITH user_night AS (
    SELECT ea.customer_id, ea.experiment_group,
           COUNT(d.order_id) AS night_orders,
           COALESCE(SUM(d.contribution_margin), 0.0) AS night_cm
    FROM experiment_assignment ea
    LEFT JOIN delivered_orders d
      ON ea.customer_id = d.customer_id AND d.since_launch = TRUE AND d.is_night = TRUE
    GROUP BY 1, 2
)
SELECT experiment_group,
       COUNT(*) AS assigned_users,
       SUM(night_orders) AS total_night_orders,
       ROUND(100.0 * AVG(CASE WHEN night_orders > 0 THEN 1.0 ELSE 0.0 END), 2) AS conversion_pct,
       ROUND(AVG(CAST(night_orders AS DOUBLE)), 4) AS night_orders_per_user,
       ROUND(AVG(night_cm), 2) AS night_cm_per_user,
       ROUND(SUM(night_cm) / NULLIF(SUM(night_orders), 0), 2) AS night_cm_per_order
FROM user_night
GROUP BY experiment_group
ORDER BY experiment_group DESC;
""".strip(),
        "explain": "Intention-to-treat (ITT) comparison over all 42,000 assigned users since launch (28 Sep 2026).",
    },
    {
        "title": "Show weekly night orders and novelty effect",
        "keywords": ["week", "weekly", "novelty", "decay", "trend"],
        "sql": """
SELECT launch_week_num,
       experiment_group,
       COUNT(*) AS night_orders,
       ROUND(SUM(contribution_margin), 2) AS total_night_cm,
       ROUND(AVG(contribution_margin), 2) AS cm_per_order
FROM delivered_orders
WHERE since_launch = TRUE AND is_night = TRUE
GROUP BY launch_week_num, experiment_group
ORDER BY launch_week_num, experiment_group DESC;
""".strip(),
        "explain": "Shows how free-delivery volume surge converges toward control by Launch Week 8 while losses persist.",
    },
    {
        "title": "Compare night vs day profitability and SLA",
        "keywords": ["night vs day", "day vs night", "on-time", "sla", "aov", "refund", "margin"],
        "sql": """
SELECT period,
       COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov_gmv,
       ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct,
       ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct,
       ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
       ROUND(AVG(net_revenue), 2) AS net_rev_per_order,
       ROUND(AVG(contribution_margin), 2) AS cm_per_order,
       ROUND(SUM(contribution_margin), 2) AS total_cm
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY period
ORDER BY period DESC;
""".strip(),
        "explain": "Full post-launch operational and contribution-margin summary comparing Night (00:00–03:59 IST) and Day.",
    },
    {
        "title": "Which hours of the night are busiest and most profitable?",
        "keywords": ["hour", "hourly", "midnight", "3am", "2am", "1am", "busiest"],
        "sql": """
SELECT hour_ist,
       COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov_gmv,
       ROUND(AVG(rider_cost), 2) AS rider_cost_po,
       ROUND(AVG(night_store_cost), 2) AS store_cost_po,
       ROUND(AVG(contribution_margin), 2) AS cm_per_order,
       ROUND(SUM(contribution_margin), 2) AS total_cm
FROM delivered_orders
WHERE since_launch = TRUE AND is_night = TRUE
GROUP BY hour_ist
ORDER BY hour_ist;
""".strip(),
        "explain": "Hour-by-hour night demand and profitability (IST).",
    },
    {
        "title": "How do promo codes perform at night vs day?",
        "keywords": ["promo", "discount", "night15", "save15", "coupon"],
        "sql": """
SELECT period,
       COALESCE(promo_code, 'NONE') AS promo_code,
       COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov_gmv,
       ROUND(AVG(discount), 2) AS avg_discount,
       ROUND(AVG(contribution_margin), 2) AS cm_per_order
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY period, promo_code
ORDER BY period DESC, orders DESC;
""".strip(),
        "explain": "Breaks down NIGHT15, SAVE15, and organic orders across Night and Day.",
    },
    {
        "title": "What is the Net GMV by city since launch?",
        "keywords": ["net gmv", "revenue", "sales", "rank", "cities"],
        "sql": """
SELECT city,
       COUNT(*) AS delivered_orders,
       ROUND(SUM(gmv), 2) AS gross_gmv,
       ROUND(SUM(refund_amount), 2) AS refunds,
       ROUND(SUM(gmv - refund_amount), 2) AS net_gmv,
       RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY city
ORDER BY net_gmv DESC;
""".strip(),
        "explain": "Ranks the four cities by Net GMV (GMV minus linked refunds) since launch.",
    },
    {
        "title": "Show data cleaning summary audit table",
        "keywords": ["clean", "duplicate", "utc", "test", "quality", "audit"],
        "sql": "SELECT issue_id, issue, rows_affected, before_count, after_count, business_impact FROM cleaning_summary;",
        "explain": "Retrieves the auditable cleaning log generated by src/cleaning.py.",
    },
]

# Quick prompt buttons
st.markdown("##### Quick Verified Questions")
bcols = st.columns(4)
clicked_intent = None
for idx, intent in enumerate(INTENTS):
    if bcols[idx % 4].button(intent["title"], key=f"btn_{idx}", use_container_width=True):
        clicked_intent = intent

user_q = st.text_input(
    "Or ask a question in plain English:",
    placeholder="e.g., Which city is losing the most money at night? / How do promo codes perform?",
)

selected_intent = clicked_intent
if selected_intent is None and user_q.strip():
    q_low = user_q.lower()
    best_score = 0
    for intent in INTENTS:
        score = sum(1 for kw in intent["keywords"] if kw in q_low)
        if score > best_score:
            best_score = score
            selected_intent = intent
    if best_score == 0:
        st.info(
            "I couldn't safely match that phrasing to a validated analytical query. "
            "Pick one of the quick questions above or run a custom read-only SQL query below!"
        )

if selected_intent is not None:
    st.markdown(f"#### {selected_intent['title']}")
    st.caption(selected_intent["explain"])
    with st.expander("View Underlying DuckDB SQL", expanded=True):
        st.code(selected_intent["sql"], language="sql")
    res_df = query_duckdb(selected_intent["sql"])
    st.dataframe(res_df, use_container_width=True, hide_index=True)

st.markdown("---")
with st.expander("Advanced: Run Custom Read-Only DuckDB SQL"):
    st.caption("Available tables: `delivered_orders`, `refunds_clean`, `cancelled_orders`, `store_nights`, `stores`, `customers`, `riders`, `experiment_assignment`, `cost_rider_by_hour`, `cleaning_summary`.")
    custom_sql = st.text_area(
        "Read-only SELECT / WITH query",
        value="SELECT city, COUNT(*) AS orders, ROUND(AVG(gmv), 2) AS aov FROM delivered_orders WHERE since_launch = TRUE GROUP BY city ORDER BY orders DESC;",
        height=110,
    )
    if st.button("Run SQL"):
        cleaned_sql = custom_sql.strip().rstrip(";")
        first_token = re.split(r"\s+", cleaned_sql)[0].upper() if cleaned_sql else ""
        if first_token not in {"SELECT", "WITH"}:
            st.error("Only read-only SELECT / WITH queries are permitted.")
        elif re.search(r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|ATTACH|COPY|PRAGMA)\b", cleaned_sql, re.I):
            st.error("Mutating SQL keywords are blocked for safety.")
        else:
            try:
                out = query_duckdb(cleaned_sql)
                st.success(f"Returned {len(out):,} rows.")
                st.dataframe(out, use_container_width=True, hide_index=True)
            except Exception as exc:
                st.error(f"SQL error: {exc}")
