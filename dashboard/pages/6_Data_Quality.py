"""Page 6: Data Quality Audit & Cleaning Log."""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from utils import PALETTE, apply_custom_css, load_csv_table, load_diagnostics, require_data_ready, style_fig

st.set_page_config(page_title="Data Quality | Zippto Night Owl", page_icon="🧹", layout="wide")
apply_custom_css()
require_data_ready()

st.markdown(
    """
    <div class="zippto-banner">
      <h1>Data Quality Audit &amp; Reproducible Cleaning Log</h1>
      <p>Raw dataset in <code>dataset/</code> is preserved read-only · Zero silent record drops · 100% DuckDB SQL vs Python reconciliation</p>
    </div>
    """,
    unsafe_allow_html=True,
)

diag = load_diagnostics()
dq_df = load_csv_table("cleaning_summary.csv")
rec_df = load_csv_table("sql_python_reconciliation.csv")

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Raw Rows", f"{diag['raw_row_count']:,}")
c2.metric("Duplicates Removed", f"{diag['duplicate_rows_removed']:,}", f"vs {diag['raw_exact_dups']:,} exact")
c3.metric("UTC Rows Converted", f"{diag['raw_utc_rows']:,}", f"{diag['midnight_error_dedup']:,} midnight fixes")
c4.metric("QA Test Removed", f"{diag['unique_test_removed']:,}", f"{diag['raw_test_rows']:,} raw")
c5.metric("Clean Delivered", f"{diag['delivered_orders_clean']:,}", "16 weeks (IST)")

# Row-count funnel waterfall
fig_wf = go.Figure(
    go.Waterfall(
        orientation="v",
        measure=["absolute", "relative", "relative", "relative", "relative", "total"],
        x=[
            "Raw Rows",
            "Duplicate<br>order_id",
            "QA / Test<br>Orders",
            "Cancelled<br>Orders",
            "Refund Rows<br>(linked to parent)",
            "Clean Delivered<br>Orders",
        ],
        y=[
            diag["raw_row_count"],
            -diag["duplicate_rows_removed"],
            -diag["unique_test_removed"],
            -diag["cancelled_rows_clean"],
            -diag["refund_rows_clean"],
            0,
        ],
        text=[
            f"{diag['raw_row_count']:,}",
            f"−{diag['duplicate_rows_removed']:,}",
            f"−{diag['unique_test_removed']:,}",
            f"−{diag['cancelled_rows_clean']:,}",
            f"−{diag['refund_rows_clean']:,}",
            f"{diag['delivered_orders_clean']:,}",
        ],
        textposition="outside",
        increasing={"marker": {"color": PALETTE["day"]}},
        decreasing={"marker": {"color": PALETTE["warning"]}},
        totals={"marker": {"color": PALETTE["positive"]}},
    )
)
st.plotly_chart(style_fig(fig_wf, "Row Reconciliation Waterfall: Raw → Clean Delivered Orders", height=380), use_container_width=True)

st.markdown("##### Complete Data Quality & Cleaning Log (`cleaning_summary.csv`)")
st.dataframe(dq_df, use_container_width=True, hide_index=True)

st.markdown("##### Automated DuckDB SQL vs Pandas Python Reconciliation")
st.dataframe(rec_df, use_container_width=True, hide_index=True)
