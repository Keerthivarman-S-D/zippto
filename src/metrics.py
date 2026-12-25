"""Compute all 12 business questions in both Python and DuckDB SQL and reconcile."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Tuple

import duckdb
import pandas as pd

from src.config import DUCKDB_PATH, PROCESSED_DATA_DIR, SQL_DIR, ensure_output_dirs


def parse_named_queries(sql_path: Path) -> Dict[str, str]:
    """Extract `-- @Q<N>: ...` SQL statements from sql/business_questions.sql."""
    text = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"--\s*@(Q\d+):([^\n]*)\n(.*?)(?=(?:\n--\s*@Q\d+:)|\Z)", re.DOTALL)
    queries: Dict[str, str] = {}
    for match in pattern.finditer(text):
        qid = match.group(1).strip()
        sql_body = match.group(3).strip().rstrip(";")
        queries[qid] = sql_body
    return queries


def execute_sql_questions(db_path: Path = DUCKDB_PATH) -> Dict[str, pd.DataFrame]:
    """Run every Q1–Q12 SQL query directly against DuckDB."""
    queries = parse_named_queries(SQL_DIR / "business_questions.sql")
    results: Dict[str, pd.DataFrame] = {}
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        for qid, sql_body in queries.items():
            results[qid] = con.execute(sql_body).df()
    finally:
        con.close()
    return results


def compute_python_questions(
    delivered: pd.DataFrame,
    store_nights: pd.DataFrame,
    experiment_assignment: pd.DataFrame,
    cleaning_diagnostics: Dict[str, int | float | str],
) -> Dict[str, Dict]:
    """Independently compute Q1–Q12 using pure Pandas for cross-verification."""
    sl = delivered.loc[delivered["since_launch"]].copy()
    night = sl.loc[sl["is_night"]]
    day = sl.loc[~sl["is_night"]]

    # Q1
    q1 = int(len(delivered))

    # Q2
    q2_df = (
        sl.groupby("city", as_index=False)
        .agg(
            delivered_orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            refunds=("refund_amount", "sum"),
        )
    )
    q2_df["net_gmv"] = q2_df["gross_gmv"] - q2_df["refunds"]
    q2_df = q2_df.sort_values("net_gmv", ascending=False).reset_index(drop=True)
    q2_df["city_rank"] = range(1, len(q2_df) + 1)

    # Q3
    q3_share = 100.0 * len(night) / len(sl)

    # Q4
    q4_night = float(night["gmv"].mean())
    q4_day = float(day["gmv"].mean())

    # Q5
    q5_night = 100.0 * float(night["is_on_time"].mean())
    q5_day = 100.0 * float(day["is_on_time"].mean())

    # Q6 (include complete store-night fixed cost spine!)
    total_fixed_store = float(store_nights["fixed_store_night_cost"].sum())
    q6_night_total_cm = (
        float(night["net_revenue"].sum())
        - float(night["rider_cost"].sum())
        - float(night["packaging_cost"].sum())
        - total_fixed_store
    )
    q6_night_cm = q6_night_total_cm / len(night)
    q6_day_total_cm = (
        float(day["net_revenue"].sum())
        - float(day["rider_cost"].sum())
        - float(day["packaging_cost"].sum())
    )
    q6_day_cm = q6_day_total_cm / len(day)

    # Q7
    sn_city = store_nights.groupby("city", as_index=False).agg(
        fixed_cost=("fixed_store_night_cost", "sum"),
        store_nights=("order_date", "count"),
    )
    q7_df = (
        night.groupby("city", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
        )
        .merge(sn_city, on="city", how="left")
    )
    q7_df["total_night_cm"] = (
        q7_df["net_revenue"] - q7_df["rider_cost"] - q7_df["packaging_cost"] - q7_df["fixed_cost"]
    )
    q7_df["cm_per_night_order"] = q7_df["total_night_cm"] / q7_df["night_orders"]
    q7_df = q7_df.sort_values("cm_per_night_order", ascending=True).reset_index(drop=True)

    # Q8
    cust_night = night.groupby("customer_id").size()
    q8_customers = int(len(cust_night))
    q8_repeat = int((cust_night >= 2).sum())
    q8_rate = 100.0 * q8_repeat / q8_customers

    # Q9
    q9_night = 100.0 * float(night["refund_amount"].sum() / night["gmv"].sum())
    q9_day = 100.0 * float(day["refund_amount"].sum() / day["gmv"].sum())

    # Q10 & Q11
    q10 = int(cleaning_diagnostics["duplicate_rows_removed"])
    q11 = int(cleaning_diagnostics["raw_utc_rows"])

    # Q12 (ITT over all assigned users)
    night_counts = night.groupby("customer_id").size().rename("night_orders")
    ea = experiment_assignment[["customer_id", "experiment_group"]].merge(
        night_counts, on="customer_id", how="left"
    )
    ea["night_orders"] = ea["night_orders"].fillna(0).astype(int)
    q12_grp = ea.groupby("experiment_group")["night_orders"].agg(["count", "sum", "mean"])
    free_mean = float(q12_grp.loc["free_delivery", "mean"])
    ctrl_mean = float(q12_grp.loc["control", "mean"])
    q12_lift = 100.0 * (free_mean / ctrl_mean - 1.0)

    return {
        "Q1": {"delivered_orders": q1},
        "Q2": {"table": q2_df},
        "Q3": {
            "night_orders": int(len(night)),
            "total_orders_since_launch": int(len(sl)),
            "night_order_share_pct": q3_share,
        },
        "Q4": {"night_aov": q4_night, "day_aov": q4_day},
        "Q5": {"night_on_time_pct": q5_night, "day_on_time_pct": q5_day},
        "Q6": {
            "night_cm_per_order": q6_night_cm,
            "day_cm_per_order": q6_day_cm,
            "night_total_cm": q6_night_total_cm,
            "day_total_cm": q6_day_total_cm,
        },
        "Q7": {"table": q7_df, "worst_city": str(q7_df.iloc[0]["city"]), "worst_cm": float(q7_df.iloc[0]["cm_per_night_order"])},
        "Q8": {
            "night_customers": q8_customers,
            "repeat_night_customers": q8_repeat,
            "night_repeat_rate_pct": q8_rate,
        },
        "Q9": {"night_refund_rate_pct": q9_night, "day_refund_rate_pct": q9_day},
        "Q10": {"duplicate_rows_removed": q10},
        "Q11": {"raw_utc_rows": q11},
        "Q12": {
            "free_delivery_users": int(q12_grp.loc["free_delivery", "count"]),
            "free_delivery_orders": int(q12_grp.loc["free_delivery", "sum"]),
            "free_delivery_per_user": free_mean,
            "control_users": int(q12_grp.loc["control", "count"]),
            "control_orders": int(q12_grp.loc["control", "sum"]),
            "control_per_user": ctrl_mean,
            "pct_lift": q12_lift,
        },
    }


def reconcile_sql_vs_python(
    sql_results: Dict[str, pd.DataFrame],
    py_results: Dict[str, Dict],
    tol: float = 0.02,
) -> pd.DataFrame:
    """Compare SQL and Python answers for every question and raise on discrepancy."""
    checks: List[Tuple[str, str, float, float]] = [
        ("Q1", "delivered_orders", float(sql_results["Q1"].iloc[0]["delivered_orders"]), float(py_results["Q1"]["delivered_orders"])),
        ("Q3", "night_order_share_pct", float(sql_results["Q3"].iloc[0]["night_order_share_pct"]), float(py_results["Q3"]["night_order_share_pct"])),
        ("Q4", "night_aov", float(sql_results["Q4"].set_index("period").loc["Night", "aov_gmv"]), float(py_results["Q4"]["night_aov"])),
        ("Q4", "day_aov", float(sql_results["Q4"].set_index("period").loc["Day", "aov_gmv"]), float(py_results["Q4"]["day_aov"])),
        ("Q5", "night_on_time_pct", float(sql_results["Q5"].set_index("period").loc["Night", "on_time_pct"]), float(py_results["Q5"]["night_on_time_pct"])),
        ("Q5", "day_on_time_pct", float(sql_results["Q5"].set_index("period").loc["Day", "on_time_pct"]), float(py_results["Q5"]["day_on_time_pct"])),
        ("Q6", "night_cm_per_order", float(sql_results["Q6"].set_index("period").loc["Night", "contribution_margin_per_order"]), float(py_results["Q6"]["night_cm_per_order"])),
        ("Q6", "day_cm_per_order", float(sql_results["Q6"].set_index("period").loc["Day", "contribution_margin_per_order"]), float(py_results["Q6"]["day_cm_per_order"])),
        ("Q7", "worst_cm_per_night_order", float(sql_results["Q7"].iloc[0]["cm_per_night_order"]), float(py_results["Q7"]["worst_cm"])),
        ("Q8", "night_repeat_rate_pct", float(sql_results["Q8"].iloc[0]["night_repeat_rate_pct"]), float(py_results["Q8"]["night_repeat_rate_pct"])),
        ("Q9", "night_refund_rate_pct", float(sql_results["Q9"].set_index("period").loc["Night", "refund_rate_pct"]), float(py_results["Q9"]["night_refund_rate_pct"])),
        ("Q9", "day_refund_rate_pct", float(sql_results["Q9"].set_index("period").loc["Day", "refund_rate_pct"]), float(py_results["Q9"]["day_refund_rate_pct"])),
        ("Q10", "duplicate_rows_removed", float(sql_results["Q10"].iloc[0]["duplicate_rows_removed"]), float(py_results["Q10"]["duplicate_rows_removed"])),
        ("Q11", "raw_utc_rows", float(sql_results["Q11"].iloc[0]["raw_utc_rows"]), float(py_results["Q11"]["raw_utc_rows"])),
        ("Q12", "free_delivery_per_user", float(sql_results["Q12"].set_index("experiment_group").loc["free_delivery", "night_orders_per_user"]), float(py_results["Q12"]["free_delivery_per_user"])),
        ("Q12", "control_per_user", float(sql_results["Q12"].set_index("experiment_group").loc["control", "night_orders_per_user"]), float(py_results["Q12"]["control_per_user"])),
        ("Q12", "pct_lift", float(sql_results["Q12"].set_index("experiment_group").loc["free_delivery", "pct_lift_vs_control"]), float(py_results["Q12"]["pct_lift"])),
    ]

    # Add per-city Q2 checks
    q2_sql = sql_results["Q2"].set_index("city")
    q2_py = py_results["Q2"]["table"].set_index("city")
    for city in q2_py.index:
        checks.append((f"Q2-{city}", "net_gmv", float(q2_sql.loc[city, "net_gmv"]), float(q2_py.loc[city, "net_gmv"])))

    rows = []
    for qid, metric, sql_val, py_val in checks:
        diff = abs(sql_val - py_val)
        passed = diff <= tol
        rows.append(
            {
                "question": qid,
                "metric": metric,
                "sql_value": sql_val,
                "python_value": py_val,
                "abs_diff": diff,
                "passed": passed,
            }
        )
    rec_df = pd.DataFrame(rows)
    if not rec_df["passed"].all():
        failed = rec_df.loc[~rec_df["passed"]]
        raise AssertionError(f"SQL vs Python reconciliation failed:\n{failed}")
    return rec_df


def build_business_answers_summary(
    sql_results: Dict[str, pd.DataFrame],
    py_results: Dict[str, Dict],
    out_dir: Path = PROCESSED_DATA_DIR,
) -> pd.DataFrame:
    """Persist structured answers table CSV and reconciliation report."""
    ensure_output_dirs()
    rec_df = reconcile_sql_vs_python(sql_results, py_results)
    rec_df.to_csv(out_dir / "sql_python_reconciliation.csv", index=False)

    q2_txt = " | ".join(
        f"#{int(r.city_rank)} {r.city}: ₹{r.net_gmv:,.2f}"
        for r in py_results["Q2"]["table"].itertuples()
    )
    summary_rows = [
        ("Q1", "Delivered orders after cleaning (16 weeks)", f"{py_results['Q1']['delivered_orders']:,}"),
        ("Q2", "Net GMV by city since launch (ranked)", q2_txt),
        ("Q3", "Night order share since launch (%)", f"{py_results['Q3']['night_order_share_pct']:.2f}% ({py_results['Q3']['night_orders']:,} / {py_results['Q3']['total_orders_since_launch']:,})"),
        ("Q4", "AOV (GMV) Night vs Day since launch", f"Night: ₹{py_results['Q4']['night_aov']:,.2f} | Day: ₹{py_results['Q4']['day_aov']:,.2f}"),
        ("Q5", "On-time % Night vs Day since launch", f"Night: {py_results['Q5']['night_on_time_pct']:.2f}% | Day: {py_results['Q5']['day_on_time_pct']:.2f}%"),
        ("Q6", "Contribution margin / order Night vs Day", f"Night: ₹{py_results['Q6']['night_cm_per_order']:,.2f} | Day: ₹{py_results['Q6']['day_cm_per_order']:,.2f}"),
        ("Q7", "City with most negative CM / night order", f"{py_results['Q7']['worst_city']} (₹{py_results['Q7']['worst_cm']:,.2f}/order)"),
        ("Q8", "Night repeat rate (≥2 night orders)", f"{py_results['Q8']['night_repeat_rate_pct']:.2f}% ({py_results['Q8']['repeat_night_customers']:,} / {py_results['Q8']['night_customers']:,})"),
        ("Q9", "Refund rate (refunded GMV / GMV) Night vs Day", f"Night: {py_results['Q9']['night_refund_rate_pct']:.2f}% | Day: {py_results['Q9']['day_refund_rate_pct']:.2f}%"),
        ("Q10", "Duplicate order rows removed", f"{py_results['Q10']['duplicate_rows_removed']:,}"),
        ("Q11", "Raw rows with UTC timestamps", f"{py_results['Q11']['raw_utc_rows']:,}"),
        ("Q12", "Night orders/user (Free vs Control) & lift", f"Free: {py_results['Q12']['free_delivery_per_user']:.4f} | Control: {py_results['Q12']['control_per_user']:.4f} | Lift: +{py_results['Q12']['pct_lift']:.2f}%"),
    ]
    ans_df = pd.DataFrame(summary_rows, columns=["question_id", "question", "answer"])
    ans_df.to_csv(out_dir / "business_answers.csv", index=False)
    return ans_df
