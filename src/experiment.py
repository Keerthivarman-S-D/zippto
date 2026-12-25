"""Intention-to-treat (ITT) experiment analysis, statistical tests, and novelty effects."""
from __future__ import annotations

from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd
from scipy import stats

from src.config import PROCESSED_DATA_DIR, ensure_output_dirs


def _bootstrap_diff_ci(
    a: np.ndarray,
    b: np.ndarray,
    n_boot: int = 2000,
    seed: int = 42,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """Non-parametric percentile bootstrap CI for mean(a) - mean(b)."""
    rng = np.random.default_rng(seed)
    n_a, n_b = len(a), len(b)
    # Vectorized chunks to keep memory small
    diffs = np.empty(n_boot, dtype=np.float64)
    chunk = 200
    for start in range(0, n_boot, chunk):
        end = min(start + chunk, n_boot)
        size = end - start
        idx_a = rng.integers(0, n_a, size=(size, n_a))
        idx_b = rng.integers(0, n_b, size=(size, n_b))
        diffs[start:end] = a[idx_a].mean(axis=1) - b[idx_b].mean(axis=1)
    lo = float(np.quantile(diffs, alpha / 2))
    hi = float(np.quantile(diffs, 1 - alpha / 2))
    return lo, hi


def _welch_ci_diff(a: np.ndarray, b: np.ndarray, alpha: float = 0.05) -> tuple[float, float, float, float]:
    """Welch's two-sample t-test returning (diff, ci_low, ci_high, p_value)."""
    mean_a, mean_b = float(a.mean()), float(b.mean())
    var_a, var_b = float(a.var(ddof=1)), float(b.var(ddof=1))
    n_a, n_b = len(a), len(b)
    se = np.sqrt(var_a / n_a + var_b / n_b)
    diff = mean_a - mean_b
    df_num = (var_a / n_a + var_b / n_b) ** 2
    df_den = ((var_a / n_a) ** 2) / (n_a - 1) + ((var_b / n_b) ** 2) / (n_b - 1)
    dof = df_num / df_den if df_den > 0 else n_a + n_b - 2
    t_crit = float(stats.t.ppf(1 - alpha / 2, dof))
    t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
    return diff, diff - t_crit * se, diff + t_crit * se, float(p_val)


def _proportion_test(
    conv_a: int, n_a: int, conv_b: int, n_b: int, alpha: float = 0.05
) -> tuple[float, float, float, float]:
    """Two-proportion z/chi-square test returning (diff, ci_low, ci_high, p_value)."""
    p_a = conv_a / n_a
    p_b = conv_b / n_b
    diff = p_a - p_b
    se_unpooled = np.sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
    z_crit = float(stats.norm.ppf(1 - alpha / 2))
    table = np.array([[conv_a, n_a - conv_a], [conv_b, n_b - conv_b]])
    _, p_val, _, _ = stats.chi2_contingency(table, correction=False)
    return diff, diff - z_crit * se_unpooled, diff + z_crit * se_unpooled, float(p_val)


def analyze_experiment(
    delivered: pd.DataFrame,
    customers: pd.DataFrame,
    experiment_assignment: pd.DataFrame,
    out_dir: Path = PROCESSED_DATA_DIR,
) -> Dict[str, pd.DataFrame]:
    """Run balance checks, ITT hypothesis tests, bootstrap CIs, and weekly novelty analysis."""
    ensure_output_dirs()

    # Build user-level master table (all 42,000 assigned users)
    pre_day = (
        delivered.loc[~delivered["since_launch"]]
        .groupby("customer_id", as_index=False)
        .agg(
            pre_orders=("order_id", "count"),
            pre_gmv=("gmv", "sum"),
            pre_cm=("contribution_margin", "sum"),
        )
    )
    post_night = (
        delivered.loc[delivered["since_launch"] & delivered["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_rev=("net_revenue", "sum"),
            night_delivery_fee=("delivery_fee", "sum"),
            night_rider_cost=("rider_cost", "sum"),
            night_pkg_cost=("packaging_cost", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            night_cm=("contribution_margin", "sum"),
        )
    )
    post_day = (
        delivered.loc[delivered["since_launch"] & ~delivered["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(
            day_orders=("order_id", "count"),
            day_gmv=("gmv", "sum"),
            day_cm=("contribution_margin", "sum"),
        )
    )

    users = (
        experiment_assignment[["customer_id", "experiment_group", "assigned_at"]]
        .merge(customers[["customer_id", "city", "signup_date"]], on="customer_id", how="left")
        .merge(pre_day, on="customer_id", how="left")
        .merge(post_night, on="customer_id", how="left")
        .merge(post_day, on="customer_id", how="left")
    )
    num_cols = [
        "pre_orders", "pre_gmv", "pre_cm",
        "night_orders", "night_gmv", "night_net_rev", "night_delivery_fee",
        "night_rider_cost", "night_pkg_cost", "night_store_cost", "night_cm",
        "day_orders", "day_gmv", "day_cm",
    ]
    users[num_cols] = users[num_cols].fillna(0.0)
    users["converted_night"] = (users["night_orders"] > 0).astype(int)
    users["total_post_orders"] = users["night_orders"] + users["day_orders"]
    users["total_post_cm"] = users["night_cm"] + users["day_cm"]
    users["signup_days_before_launch"] = (
        pd.Timestamp("2026-09-28") - pd.to_datetime(users["signup_date"])
    ).dt.days

    treat = users.loc[users["experiment_group"] == "free_delivery"]
    ctrl = users.loc[users["experiment_group"] == "control"]

    # 1. Randomization Balance & SRM check
    n_treat, n_ctrl = len(treat), len(ctrl)
    srm_stat, srm_p = stats.chisquare([n_treat, n_ctrl])
    city_ct = pd.crosstab(users["city"], users["experiment_group"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    balance_rows = [
        {
            "check": "Sample Ratio Mismatch (50/50 split)",
            "free_delivery": f"{n_treat:,} ({100*n_treat/len(users):.2f}%)",
            "control": f"{n_ctrl:,} ({100*n_ctrl/len(users):.2f}%)",
            "test": "Chi-square goodness of fit",
            "p_value": round(float(srm_p), 4),
            "balanced": bool(srm_p >= 0.05),
        },
        {
            "check": "City distribution balance",
            "free_delivery": f"4 cities (chi2={city_chi2:.2f})",
            "control": f"4 cities",
            "test": "Chi-square independence",
            "p_value": round(float(city_p), 4),
            "balanced": bool(city_p >= 0.05),
        },
    ]
    for col, label in [
        ("signup_days_before_launch", "Account tenure (days before launch)"),
        ("pre_orders", "Pre-launch orders (Weeks 1-8)"),
        ("pre_gmv", "Pre-launch GMV (INR, Weeks 1-8)"),
        ("pre_cm", "Pre-launch CM (INR, Weeks 1-8)"),
    ]:
        d, lo, hi, p = _welch_ci_diff(treat[col].to_numpy(), ctrl[col].to_numpy())
        balance_rows.append(
            {
                "check": label,
                "free_delivery": f"{treat[col].mean():.3f}",
                "control": f"{ctrl[col].mean():.3f}",
                "test": "Welch's t-test",
                "p_value": round(p, 4),
                "balanced": bool(p >= 0.05),
            }
        )
    balance_df = pd.DataFrame(balance_rows)

    # 2. Primary ITT Outcome Metrics with CIs & Tests
    metrics_rows = []

    def add_continuous(metric: str, a_vals: np.ndarray, b_vals: np.ndarray, test_name: str, use_bootstrap: bool = False):
        diff, lo, hi, p = _welch_ci_diff(a_vals, b_vals)
        boot_lo, boot_hi = _bootstrap_diff_ci(a_vals, b_vals, n_boot=1000) if use_bootstrap else (np.nan, np.nan)
        mean_a, mean_b = float(a_vals.mean()), float(b_vals.mean())
        pct_lift = 100.0 * (mean_a / mean_b - 1.0) if mean_b != 0 else np.nan
        metrics_rows.append(
            {
                "metric": metric,
                "free_delivery": round(mean_a, 4),
                "control": round(mean_b, 4),
                "abs_diff": round(diff, 4),
                "pct_lift": round(pct_lift, 2) if not np.isnan(pct_lift) else np.nan,
                "ci_95_low": round(lo, 4),
                "ci_95_high": round(hi, 4),
                "boot_ci_low": round(boot_lo, 4) if not np.isnan(boot_lo) else np.nan,
                "boot_ci_high": round(boot_hi, 4) if not np.isnan(boot_hi) else np.nan,
                "p_value": p,
                "statistically_significant": bool(p < 0.05),
                "test": test_name,
            }
        )

    # Conversion rate (proportion test / chi-square)
    conv_t, conv_c = int(treat["converted_night"].sum()), int(ctrl["converted_night"].sum())
    diff_c, lo_c, hi_c, p_c = _proportion_test(conv_t, n_treat, conv_c, n_ctrl)
    p_t_val, p_c_val = conv_t / n_treat, conv_c / n_ctrl
    metrics_rows.append(
        {
            "metric": "Night conversion rate (%)",
            "free_delivery": round(100.0 * p_t_val, 4),
            "control": round(100.0 * p_c_val, 4),
            "abs_diff": round(100.0 * diff_c, 4),
            "pct_lift": round(100.0 * (p_t_val / p_c_val - 1.0), 2),
            "ci_95_low": round(100.0 * lo_c, 4),
            "ci_95_high": round(100.0 * hi_c, 4),
            "boot_ci_low": np.nan,
            "boot_ci_high": np.nan,
            "p_value": p_c,
            "statistically_significant": bool(p_c < 0.05),
            "test": "Chi-square / 2-prop z-test",
        }
    )

    add_continuous("Night orders per assigned user (ITT)", treat["night_orders"].to_numpy(), ctrl["night_orders"].to_numpy(), "Welch's t-test + Bootstrap", use_bootstrap=True)
    add_continuous(
        "Night orders per night buyer (freq)",
        treat.loc[treat["night_orders"] > 0, "night_orders"].to_numpy(),
        ctrl.loc[ctrl["night_orders"] > 0, "night_orders"].to_numpy(),
        "Welch's t-test (conditional)",
    )
    add_continuous("Night GMV per assigned user (INR)", treat["night_gmv"].to_numpy(), ctrl["night_gmv"].to_numpy(), "Welch's t-test")
    add_continuous("Night CM per assigned user (INR)", treat["night_cm"].to_numpy(), ctrl["night_cm"].to_numpy(), "Welch's t-test + Bootstrap", use_bootstrap=True)
    add_continuous("Day orders per assigned user (ITT)", treat["day_orders"].to_numpy(), ctrl["day_orders"].to_numpy(), "Welch's t-test")
    add_continuous("Total orders per assigned user (Night+Day)", treat["total_post_orders"].to_numpy(), ctrl["total_post_orders"].to_numpy(), "Welch's t-test")
    add_continuous("Total CM per assigned user (Night+Day, INR)", treat["total_post_cm"].to_numpy(), ctrl["total_post_cm"].to_numpy(), "Welch's t-test + Bootstrap", use_bootstrap=True)

    # Order-level AOV & CM per night order (conditional on orders placed)
    night_sl = delivered.loc[delivered["since_launch"] & delivered["is_night"]]
    n_t = night_sl.loc[night_sl["experiment_group"] == "free_delivery"]
    n_c = night_sl.loc[night_sl["experiment_group"] == "control"]
    add_continuous("Night AOV (INR, order-level)", n_t["gmv"].to_numpy(), n_c["gmv"].to_numpy(), "Welch's t-test (order-level)")
    add_continuous("Night CM per order (INR, order-level)", n_t["contribution_margin"].to_numpy(), n_c["contribution_margin"].to_numpy(), "Welch's t-test (order-level)")

    summary_df = pd.DataFrame(metrics_rows)

    # 3. Weekly Novelty Effect (Launch Weeks 1..8)
    weekly_rows = []
    for lw in range(1, 9):
        sub_o = delivered.loc[(delivered["launch_week_num"] == lw) & delivered["is_night"]]
        u_w = experiment_assignment[["customer_id", "experiment_group"]].merge(
            sub_o.groupby("customer_id", as_index=False).agg(
                night_orders=("order_id", "count"),
                night_cm=("contribution_margin", "sum"),
                night_gmv=("gmv", "sum"),
            ),
            on="customer_id",
            how="left",
        )
        u_w[["night_orders", "night_cm", "night_gmv"]] = u_w[["night_orders", "night_cm", "night_gmv"]].fillna(0.0)
        t_w = u_w.loc[u_w["experiment_group"] == "free_delivery"]
        c_w = u_w.loc[u_w["experiment_group"] == "control"]
        d_ord, lo_ord, hi_ord, p_ord = _welch_ci_diff(t_w["night_orders"].to_numpy(), c_w["night_orders"].to_numpy())
        d_cm, _, _, p_cm = _welch_ci_diff(t_w["night_cm"].to_numpy(), c_w["night_cm"].to_numpy())
        week_start = str(sub_o["week_start"].min().date()) if len(sub_o) else ""
        weekly_rows.append(
            {
                "launch_week": lw,
                "overall_week": lw + 8,
                "week_start": week_start,
                "free_delivery_orders": int(t_w["night_orders"].sum()),
                "control_orders": int(c_w["night_orders"].sum()),
                "free_orders_per_user": float(t_w["night_orders"].mean()),
                "control_orders_per_user": float(c_w["night_orders"].mean()),
                "diff_orders_per_user": float(d_ord),
                "ci_low": float(lo_ord),
                "ci_high": float(hi_ord),
                "pct_lift": float(100.0 * (t_w["night_orders"].mean() / c_w["night_orders"].mean() - 1.0)),
                "p_value_orders": float(p_ord),
                "free_cm_per_user": float(t_w["night_cm"].mean()),
                "control_cm_per_user": float(c_w["night_cm"].mean()),
                "diff_cm_per_user": float(d_cm),
                "p_value_cm": float(p_cm),
            }
        )
    weekly_df = pd.DataFrame(weekly_rows)

    # 4. City-level experiment breakdown
    city_exp_rows = []
    for city in sorted(users["city"].unique()):
        uc = users.loc[users["city"] == city]
        tc = uc.loc[uc["experiment_group"] == "free_delivery"]
        cc = uc.loc[uc["experiment_group"] == "control"]
        _, _, _, p_ord = _welch_ci_diff(tc["night_orders"].to_numpy(), cc["night_orders"].to_numpy())
        city_exp_rows.append(
            {
                "city": city,
                "free_users": len(tc),
                "control_users": len(cc),
                "free_orders_per_user": float(tc["night_orders"].mean()),
                "control_orders_per_user": float(cc["night_orders"].mean()),
                "pct_lift": float(100.0 * (tc["night_orders"].mean() / cc["night_orders"].mean() - 1.0)),
                "p_value": float(p_ord),
                "free_cm_per_user": float(tc["night_cm"].mean()),
                "control_cm_per_user": float(cc["night_cm"].mean()),
            }
        )
    city_exp_df = pd.DataFrame(city_exp_rows)

    # Save
    balance_df.to_csv(out_dir / "experiment_balance.csv", index=False)
    summary_df.to_csv(out_dir / "experiment_summary.csv", index=False)
    weekly_df.to_csv(out_dir / "experiment_weekly.csv", index=False)
    city_exp_df.to_csv(out_dir / "experiment_city.csv", index=False)
    users.to_parquet(out_dir / "experiment_user_level.parquet", index=False)

    return {
        "balance": balance_df,
        "summary": summary_df,
        "weekly": weekly_df,
        "city": city_exp_df,
        "users": users,
    }
