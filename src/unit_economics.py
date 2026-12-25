"""Unit economics & contribution margin modeling (cost_sheet.json + store-night spine)."""
from __future__ import annotations

from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd

from src.config import PROCESSED_DATA_DIR, ensure_output_dirs, load_cost_sheet


def compute_unit_economics(
    delivered: pd.DataFrame,
    store_nights: pd.DataFrame,
    out_dir: Path = PROCESSED_DATA_DIR,
) -> Dict[str, pd.DataFrame]:
    """Generate hourly, city, night-vs-day, sensitivity, and break-even tables."""
    ensure_output_dirs()
    cost_sheet = load_cost_sheet()
    store_night_rate = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    gm_rate = float(cost_sheet["gross_margin_on_goods"])

    sl = delivered.loc[delivered["since_launch"]].copy()

    # 1. Night vs Day summary (exact store-night spine included)
    total_fixed_store = float(store_nights["fixed_store_night_cost"].sum())
    nd_rows = []
    for period in ["Night", "Day"]:
        sub = sl.loc[sl["period"] == period]
        n = len(sub)
        fixed_cost = total_fixed_store if period == "Night" else 0.0
        net_rev = float(sub["net_revenue"].sum())
        rider = float(sub["rider_cost"].sum())
        pkg = float(sub["packaging_cost"].sum())
        total_cm = net_rev - rider - pkg - fixed_cost
        total_cm_gm_adj = float(sub["net_revenue_refund_adj"].sum()) - rider - pkg - fixed_cost
        total_cm_full_ref = total_cm - float(sub["refund_amount"].sum())

        nd_rows.append(
            {
                "period": period,
                "orders": n,
                "gross_gmv": float(sub["gmv"].sum()),
                "refunds": float(sub["refund_amount"].sum()),
                "net_gmv": float(sub["net_gmv"].sum()),
                "discounts": float(sub["discount"].sum()),
                "delivery_fees": float(sub["delivery_fee"].sum()),
                "goods_margin": float((gm_rate * (sub["gmv"] - sub["discount"])).sum()),
                "net_revenue": net_rev,
                "rider_cost": rider,
                "packaging_cost": pkg,
                "night_store_cost": fixed_cost,
                "contribution_margin": total_cm,
                "aov_gmv": float(sub["gmv"].mean()),
                "discount_per_order": float(sub["discount"].mean()),
                "delivery_fee_per_order": float(sub["delivery_fee"].mean()),
                "goods_margin_per_order": float((gm_rate * (sub["gmv"] - sub["discount"])).mean()),
                "net_rev_per_order": net_rev / n,
                "rider_cost_per_order": rider / n,
                "packaging_cost_per_order": pkg / n,
                "night_store_cost_per_order": fixed_cost / n,
                "cm_per_order": total_cm / n,
                "cm_per_order_refund_gm_adj": total_cm_gm_adj / n,
                "cm_per_order_full_refund_loss": total_cm_full_ref / n,
                "cm_margin_pct_of_net_rev": 100.0 * total_cm / net_rev,
            }
        )
    night_day_df = pd.DataFrame(nd_rows)

    # 2. City x Period profitability
    sn_city = store_nights.groupby("city", as_index=False).agg(
        store_nights=("order_date", "count"),
        zero_order_nights=("is_zero_order_night", "sum"),
        fixed_store_cost=("fixed_store_night_cost", "sum"),
    )
    city_df = (
        sl.groupby(["city", "period"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            refunds=("refund_amount", "sum"),
            net_gmv=("net_gmv", "sum"),
            discounts=("discount", "sum"),
            delivery_fees=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
            avg_delivered_min=("delivered_minutes", "mean"),
        )
        .merge(sn_city, on="city", how="left")
    )
    city_df["night_store_cost"] = np.where(
        city_df["period"] == "Night", city_df["fixed_store_cost"], 0.0
    )
    city_df["store_nights"] = np.where(
        city_df["period"] == "Night", city_df["store_nights"], 0
    )
    city_df["zero_order_nights"] = np.where(
        city_df["period"] == "Night", city_df["zero_order_nights"], 0
    )
    city_df.drop(columns=["fixed_store_cost"], inplace=True)
    city_df["contribution_margin"] = (
        city_df["net_revenue"]
        - city_df["rider_cost"]
        - city_df["packaging_cost"]
        - city_df["night_store_cost"]
    )
    city_df["aov_gmv"] = city_df["gross_gmv"] / city_df["orders"]
    city_df["refund_rate_pct"] = 100.0 * city_df["refunds"] / city_df["gross_gmv"]
    city_df["net_rev_per_order"] = city_df["net_revenue"] / city_df["orders"]
    city_df["rider_cost_per_order"] = city_df["rider_cost"] / city_df["orders"]
    city_df["packaging_cost_per_order"] = city_df["packaging_cost"] / city_df["orders"]
    city_df["night_store_cost_per_order"] = city_df["night_store_cost"] / city_df["orders"]
    city_df["cm_per_order"] = city_df["contribution_margin"] / city_df["orders"]
    city_df["cm_before_store_cost_per_order"] = (
        city_df["net_revenue"] - city_df["rider_cost"] - city_df["packaging_cost"]
    ) / city_df["orders"]
    city_df["orders_per_store_night"] = np.where(
        city_df["store_nights"] > 0, city_df["orders"] / city_df["store_nights"], np.nan
    )
    city_df = city_df.sort_values(["period", "cm_per_order"], ascending=[False, True]).reset_index(drop=True)

    # 3. Hourly profitability since launch
    hourly_df = (
        sl.groupby(["hour_ist", "period"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            refunds=("refund_amount", "sum"),
            discounts=("discount", "sum"),
            delivery_fees=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            contribution_margin=("contribution_margin", "sum"),
            on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
        )
        .sort_values("hour_ist")
        .reset_index(drop=True)
    )
    hourly_df["aov_gmv"] = hourly_df["gross_gmv"] / hourly_df["orders"]
    hourly_df["net_rev_per_order"] = hourly_df["net_revenue"] / hourly_df["orders"]
    hourly_df["rider_cost_per_order"] = hourly_df["rider_cost"] / hourly_df["orders"]
    hourly_df["packaging_cost_per_order"] = hourly_df["packaging_cost"] / hourly_df["orders"]
    hourly_df["store_cost_per_order"] = hourly_df["night_store_cost"] / hourly_df["orders"]
    hourly_df["cm_per_order"] = hourly_df["contribution_margin"] / hourly_df["orders"]
    hourly_df["cm_before_store_cost_per_order"] = (
        hourly_df["net_revenue"] - hourly_df["rider_cost"] - hourly_df["packaging_cost"]
    ) / hourly_df["orders"]

    # 4. Break-even analysis per city (for Night delivery)
    #    CM before store cost per order = variable contribution margin (vCM).
    #    Break-even orders per store-night = ₹2,300 / vCM (if vCM > 0).
    night_city = city_df.loc[city_df["period"] == "Night"].copy()
    be_rows = []
    for r in night_city.itertuples():
        vcm = float(r.cm_before_store_cost_per_order)
        be_orders_sn = store_night_rate / vcm if vcm > 0 else np.inf
        current_orders_sn = float(r.orders_per_store_night)
        # Also break-even AOV at current volume, discount rate, delivery fee & rider cost
        avg_disc_rate = float(r.discounts / r.gross_gmv)
        avg_del_fee = float(r.delivery_fees / r.orders)
        avg_store_alloc = float(r.night_store_cost_per_order)
        avg_rider = float(r.rider_cost_per_order)
        total_cost_per_order = avg_rider + pkg_cost + avg_store_alloc
        be_aov = (total_cost_per_order - avg_del_fee) / (gm_rate * (1.0 - avg_disc_rate))
        # Break-even delivery fee at current volume & AOV
        avg_goods_margin = float(gm_rate * (r.gross_gmv - r.discounts) / r.orders)
        be_del_fee = total_cost_per_order - avg_goods_margin
        be_rows.append(
            {
                "city": r.city,
                "current_orders_per_store_night": round(current_orders_sn, 2),
                "var_cm_per_order": round(vcm, 2),
                "fixed_cost_per_store_night": store_night_rate,
                "breakeven_orders_per_store_night": round(be_orders_sn, 2),
                "volume_gap_pct": round(100.0 * (be_orders_sn / current_orders_sn - 1.0), 1),
                "current_aov": round(float(r.aov_gmv), 2),
                "breakeven_aov_at_current_vol": round(be_aov, 2),
                "current_avg_delivery_fee": round(avg_del_fee, 2),
                "breakeven_delivery_fee": round(be_del_fee, 2),
                "current_cm_per_order": round(float(r.cm_per_order), 2),
                "total_night_cm": round(float(r.contribution_margin), 2),
            }
        )
    # Add overall Night row
    night_row = night_day_df.loc[night_day_df["period"] == "Night"].iloc[0]
    overall_vcm = (night_row["net_revenue"] - night_row["rider_cost"] - night_row["packaging_cost"]) / night_row["orders"]
    overall_sn = len(store_nights)
    overall_opsn = night_row["orders"] / overall_sn
    overall_be_opsn = store_night_rate / overall_vcm
    overall_disc_rate = night_row["discounts"] / night_row["gross_gmv"]
    overall_avg_fee = night_row["delivery_fees"] / night_row["orders"]
    overall_tot_cost = night_row["rider_cost_per_order"] + pkg_cost + night_row["night_store_cost_per_order"]
    overall_be_aov = (overall_tot_cost - overall_avg_fee) / (gm_rate * (1.0 - overall_disc_rate))
    overall_be_fee = overall_tot_cost - night_row["goods_margin_per_order"]
    be_rows.append(
        {
            "city": "ALL CITIES (Night)",
            "current_orders_per_store_night": round(overall_opsn, 2),
            "var_cm_per_order": round(overall_vcm, 2),
            "fixed_cost_per_store_night": store_night_rate,
            "breakeven_orders_per_store_night": round(overall_be_opsn, 2),
            "volume_gap_pct": round(100.0 * (overall_be_opsn / overall_opsn - 1.0), 1),
            "current_aov": round(night_row["aov_gmv"], 2),
            "breakeven_aov_at_current_vol": round(overall_be_aov, 2),
            "current_avg_delivery_fee": round(overall_avg_fee, 2),
            "breakeven_delivery_fee": round(overall_be_fee, 2),
            "current_cm_per_order": round(night_row["cm_per_order"], 2),
            "total_night_cm": round(night_row["contribution_margin"], 2),
        }
    )
    breakeven_df = pd.DataFrame(be_rows)

    # 5. Night profitability by fee / promo / experiment segment
    night_sl = sl.loc[sl["is_night"]].copy()
    night_sl["segment"] = np.where(
        night_sl["experiment_group"] == "free_delivery",
        "Free Delivery (₹0 fee)",
        "Control (₹25 fee)",
    )
    seg_df = (
        night_sl.groupby("segment", as_index=False)
        .agg(
            orders=("order_id", "count"),
            aov_gmv=("gmv", "mean"),
            discount_per_order=("discount", "mean"),
            delivery_fee_per_order=("delivery_fee", "mean"),
            net_rev_per_order=("net_revenue", "mean"),
            rider_cost_per_order=("rider_cost", "mean"),
            packaging_cost_per_order=("packaging_cost", "mean"),
            store_cost_per_order=("night_store_cost", "mean"),
            cm_per_order=("contribution_margin", "mean"),
            total_cm=("contribution_margin", "sum"),
        )
    )

    # Save CSVs
    night_day_df.to_csv(out_dir / "unit_economics_night_day.csv", index=False)
    city_df.to_csv(out_dir / "unit_economics_city.csv", index=False)
    hourly_df.to_csv(out_dir / "unit_economics_hourly.csv", index=False)
    breakeven_df.to_csv(out_dir / "unit_economics_breakeven.csv", index=False)
    seg_df.to_csv(out_dir / "unit_economics_night_segments.csv", index=False)

    return {
        "night_day": night_day_df,
        "city": city_df,
        "hourly": hourly_df,
        "breakeven": breakeven_df,
        "night_segments": seg_df,
    }
