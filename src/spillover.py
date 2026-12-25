"""Bonus A: Daytime spillover analysis (pre/post DiD + propensity/baseline check)."""
from __future__ import annotations

from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd
from scipy import stats

from src.config import PROCESSED_DATA_DIR, ensure_output_dirs


def analyze_daytime_spillover(
    delivered: pd.DataFrame,
    customers: pd.DataFrame,
    experiment_assignment: pd.DataFrame,
    out_dir: Path = PROCESSED_DATA_DIR,
) -> Dict[str, pd.DataFrame]:
    """Test whether night ordering creates incremental daytime ordering habits.

    Uses TWO complementary lenses:
    1. Causal ITT check: free_delivery vs control daytime orders (zero confounding!)
    2. Observational DiD: night adopters vs non-adopters (post - pre daytime orders),
       plus stratified comparison by pre-launch order frequency band to control for
       selection bias.
    """
    ensure_output_dirs()

    pre = (
        delivered.loc[~delivered["since_launch"]]
        .groupby("customer_id", as_index=False)
        .agg(pre_day_orders=("order_id", "count"), pre_day_gmv=("gmv", "sum"))
    )
    post_day = (
        delivered.loc[delivered["since_launch"] & ~delivered["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(post_day_orders=("order_id", "count"), post_day_gmv=("gmv", "sum"))
    )
    post_night = (
        delivered.loc[delivered["since_launch"] & delivered["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(post_night_orders=("order_id", "count"))
    )

    panel = (
        customers[["customer_id", "city"]]
        .merge(experiment_assignment[["customer_id", "experiment_group"]], on="customer_id", how="left")
        .merge(pre, on="customer_id", how="left")
        .merge(post_day, on="customer_id", how="left")
        .merge(post_night, on="customer_id", how="left")
    )
    panel[["pre_day_orders", "pre_day_gmv", "post_day_orders", "post_day_gmv", "post_night_orders"]] = (
        panel[["pre_day_orders", "pre_day_gmv", "post_day_orders", "post_day_gmv", "post_night_orders"]].fillna(0.0)
    )
    panel["is_night_adopter"] = (panel["post_night_orders"] >= 1).astype(int)
    panel["day_orders_delta"] = panel["post_day_orders"] - panel["pre_day_orders"]
    panel["day_gmv_delta"] = panel["post_day_gmv"] - panel["pre_day_gmv"]

    # 1. Causal ITT daytime check (cleanest test — randomized!)
    itt_t = panel.loc[panel["experiment_group"] == "free_delivery"]
    itt_c = panel.loc[panel["experiment_group"] == "control"]
    t_itt_post, p_itt_post = stats.ttest_ind(itt_t["post_day_orders"], itt_c["post_day_orders"], equal_var=False)
    t_itt_did, p_itt_did = stats.ttest_ind(itt_t["day_orders_delta"], itt_c["day_orders_delta"], equal_var=False)

    # 2. Observational DiD: night adopters vs non-adopters
    adopters = panel.loc[panel["is_night_adopter"] == 1]
    non_adopters = panel.loc[panel["is_night_adopter"] == 0]
    t_obs_did, p_obs_did = stats.ttest_ind(adopters["day_orders_delta"], non_adopters["day_orders_delta"], equal_var=False)
    t_obs_pre, p_obs_pre = stats.ttest_ind(adopters["pre_day_orders"], non_adopters["pre_day_orders"], equal_var=False)

    # 3. Pre-launch frequency-matched strata
    panel["pre_freq_band"] = pd.cut(
        panel["pre_day_orders"],
        bins=[-1, 0, 2, 5, 10, 1000],
        labels=["0 orders", "1-2 orders", "3-5 orders", "6-10 orders", "11+ orders"],
    )
    strata_rows = []
    for band, grp in panel.groupby("pre_freq_band", observed=False):
        a = grp.loc[grp["is_night_adopter"] == 1]
        b = grp.loc[grp["is_night_adopter"] == 0]
        if len(a) > 10 and len(b) > 10:
            diff = float(a["day_orders_delta"].mean() - b["day_orders_delta"].mean())
            _, p_val = stats.ttest_ind(a["day_orders_delta"], b["day_orders_delta"], equal_var=False)
            strata_rows.append(
                {
                    "pre_freq_band": str(band),
                    "night_adopters": len(a),
                    "non_adopters": len(b),
                    "adopter_pre_day": round(float(a["pre_day_orders"].mean()), 3),
                    "non_adopter_pre_day": round(float(b["pre_day_orders"].mean()), 3),
                    "adopter_post_day": round(float(a["post_day_orders"].mean()), 3),
                    "non_adopter_post_day": round(float(b["post_day_orders"].mean()), 3),
                    "adopter_delta": round(float(a["day_orders_delta"].mean()), 3),
                    "non_adopter_delta": round(float(b["day_orders_delta"].mean()), 3),
                    "did_diff": round(diff, 3),
                    "p_value": round(float(p_val), 4),
                }
            )
    strata_df = pd.DataFrame(strata_rows)

    summary_rows = [
        {
            "analysis": "Causal ITT (Free Delivery vs Control) — Post-launch day orders",
            "group_a_label": "free_delivery",
            "group_a_mean": round(float(itt_t["post_day_orders"].mean()), 4),
            "group_b_label": "control",
            "group_b_mean": round(float(itt_c["post_day_orders"].mean()), 4),
            "difference": round(float(itt_t["post_day_orders"].mean() - itt_c["post_day_orders"].mean()), 4),
            "p_value": round(float(p_itt_post), 4),
            "significant_005": bool(p_itt_post < 0.05),
            "note": "Randomized comparison; eliminates self-selection bias.",
        },
        {
            "analysis": "Causal ITT DiD (Free Delivery vs Control) — Delta day orders",
            "group_a_label": "free_delivery",
            "group_a_mean": round(float(itt_t["day_orders_delta"].mean()), 4),
            "group_b_label": "control",
            "group_b_mean": round(float(itt_c["day_orders_delta"].mean()), 4),
            "difference": round(float(itt_t["day_orders_delta"].mean() - itt_c["day_orders_delta"].mean()), 4),
            "p_value": round(float(p_itt_did), 4),
            "significant_005": bool(p_itt_did < 0.05),
            "note": "Randomized difference-in-differences (post - pre daytime orders).",
        },
        {
            "analysis": "Observational Baseline — Pre-launch day orders (selection check)",
            "group_a_label": "night_adopter",
            "group_a_mean": round(float(adopters["pre_day_orders"].mean()), 4),
            "group_b_label": "non_adopter",
            "group_b_mean": round(float(non_adopters["pre_day_orders"].mean()), 4),
            "difference": round(float(adopters["pre_day_orders"].mean() - non_adopters["pre_day_orders"].mean()), 4),
            "p_value": round(float(p_obs_pre), 4),
            "significant_005": bool(p_obs_pre < 0.05),
            "note": "Tests whether heavier existing customers self-select into night delivery.",
        },
        {
            "analysis": "Observational DiD (Adopters vs Non-Adopters) — Delta day orders",
            "group_a_label": "night_adopter",
            "group_a_mean": round(float(adopters["day_orders_delta"].mean()), 4),
            "group_b_label": "non_adopter",
            "group_b_mean": round(float(non_adopters["day_orders_delta"].mean()), 4),
            "difference": round(float(adopters["day_orders_delta"].mean() - non_adopters["day_orders_delta"].mean()), 4),
            "p_value": round(float(p_obs_did), 4),
            "significant_005": bool(p_obs_did < 0.05),
            "note": "Subject to selection bias; compare against randomized ITT check above.",
        },
    ]
    summary_df = pd.DataFrame(summary_rows)

    summary_df.to_csv(out_dir / "spillover_analysis.csv", index=False)
    strata_df.to_csv(out_dir / "spillover_strata.csv", index=False)
    return {"summary": summary_df, "strata": strata_df}
