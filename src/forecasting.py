"""Bonus B: Four-week night demand forecasting with time-based holdout evaluation."""
from __future__ import annotations

from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from src.config import PROCESSED_DATA_DIR, ensure_output_dirs


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    err = y_true - y_pred
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    mape = float(100.0 * np.mean(np.abs(err) / np.maximum(np.abs(y_true), 1.0)))
    return {"mae": mae, "rmse": rmse, "mape_pct": mape}


def _fit_seasonal_ridge(train: pd.DataFrame, horizon_dates: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    """Fit trend + day-of-week Ridge regression on daily night order counts."""
    t_train = np.arange(len(train), dtype=np.float64)
    dow_train = pd.get_dummies(train["date"].dt.dayofweek, prefix="dow", drop_first=False, dtype=float)
    for d in range(7):
        col = f"dow_{d}"
        if col not in dow_train.columns:
            dow_train[col] = 0.0
    dow_train = dow_train[[f"dow_{d}" for d in range(7)]]
    X_train = np.column_stack([t_train, dow_train.to_numpy()])
    y_train = train["night_orders"].to_numpy(dtype=np.float64)

    model = Ridge(alpha=1.0)
    model.fit(X_train, y_train)
    train_pred = model.predict(X_train)
    resid_std = float(np.std(y_train - train_pred, ddof=1))

    t_fut = np.arange(len(train), len(train) + len(horizon_dates), dtype=np.float64)
    dow_fut = np.zeros((len(horizon_dates), 7), dtype=np.float64)
    for i, d in enumerate(horizon_dates.dayofweek):
        dow_fut[i, d] = 1.0
    X_fut = np.column_stack([t_fut, dow_fut])
    preds = np.maximum(0.0, model.predict(X_fut))
    return preds, np.full(len(preds), resid_std)


def _fit_holt_winters(train_y: np.ndarray, horizon: int) -> tuple[np.ndarray, np.ndarray]:
    """Fit additive Holt-Winters model with 7-day weekly seasonality."""
    model = ExponentialSmoothing(
        train_y,
        trend="add",
        seasonal="add",
        seasonal_periods=7,
        initialization_method="estimated",
    ).fit(optimized=True)
    preds = np.maximum(0.0, np.asarray(model.forecast(horizon), dtype=np.float64))
    resid_std = float(np.std(model.resid, ddof=1))
    # Expand interval slightly with horizon sqrt(h) for realistic multi-step uncertainty
    scales = resid_std * np.sqrt(1.0 + 0.08 * np.arange(horizon))
    return preds, scales


def _fit_seasonal_naive(train_y: np.ndarray, horizon: int) -> tuple[np.ndarray, np.ndarray]:
    """7-day seasonal naive baseline."""
    last_week = train_y[-7:]
    preds = np.array([last_week[i % 7] for i in range(horizon)], dtype=np.float64)
    # In-sample 7-day lag residuals
    resid = train_y[7:] - train_y[:-7]
    resid_std = float(np.std(resid, ddof=1))
    return preds, np.full(horizon, resid_std)


def run_night_forecast(
    delivered: pd.DataFrame,
    out_dir: Path = PROCESSED_DATA_DIR,
) -> Dict[str, pd.DataFrame]:
    """Evaluate 3 models on a 14-day time-based holdout and forecast next 28 days (4 weeks)."""
    ensure_output_dirs()

    night_sl = delivered.loc[delivered["since_launch"] & delivered["is_night"]].copy()
    daily = (
        night_sl.groupby("order_date", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_cm=("contribution_margin", "sum"),
        )
        .rename(columns={"order_date": "date"})
        .sort_values("date")
        .reset_index(drop=True)
    )
    daily["day_name"] = daily["date"].dt.day_name()
    daily["is_weekend"] = daily["date"].dt.dayofweek >= 5

    # Time-based holdout: first 42 days (6 weeks) train, last 14 days (2 weeks) test
    holdout_days = 14
    train = daily.iloc[:-holdout_days].copy()
    test = daily.iloc[-holdout_days:].copy()
    y_train = train["night_orders"].to_numpy(dtype=np.float64)
    y_test = test["night_orders"].to_numpy(dtype=np.float64)

    pred_naive, _ = _fit_seasonal_naive(y_train, holdout_days)
    pred_hw, _ = _fit_holt_winters(y_train, holdout_days)
    pred_ridge, _ = _fit_seasonal_ridge(train, pd.DatetimeIndex(test["date"]))

    eval_rows = []
    model_preds = {
        "Seasonal Naive (7d lag)": pred_naive,
        "Holt-Winters (Add, s=7)": pred_hw,
        "Ridge Regression (Trend + DoW)": pred_ridge,
    }
    for name, preds in model_preds.items():
        m = _metrics(y_test, preds)
        eval_rows.append(
            {
                "model": name,
                "holdout_days": holdout_days,
                "mae": round(m["mae"], 2),
                "rmse": round(m["rmse"], 2),
                "mape_pct": round(m["mape_pct"], 2),
            }
        )
    eval_df = pd.DataFrame(eval_rows).sort_values("rmse").reset_index(drop=True)
    eval_df["selected"] = False
    eval_df.loc[0, "selected"] = True
    best_model = str(eval_df.iloc[0]["model"])

    # Store holdout predictions for plotting
    holdout_df = test[["date", "night_orders"]].copy()
    holdout_df["seasonal_naive"] = np.round(pred_naive, 1)
    holdout_df["holt_winters"] = np.round(pred_hw, 1)
    holdout_df["ridge_trend_dow"] = np.round(pred_ridge, 1)

    # Refit selected model on all 56 days and forecast next 28 days (4 weeks)
    horizon = 28
    future_dates = pd.date_range(daily["date"].max() + pd.Timedelta(days=1), periods=horizon, freq="D")
    y_all = daily["night_orders"].to_numpy(dtype=np.float64)

    if best_model.startswith("Holt-Winters"):
        fut_pred, fut_std = _fit_holt_winters(y_all, horizon)
    elif best_model.startswith("Ridge"):
        fut_pred, fut_std = _fit_seasonal_ridge(daily, future_dates)
    else:
        fut_pred, fut_std = _fit_seasonal_naive(y_all, horizon)

    forecast_df = pd.DataFrame(
        {
            "date": future_dates,
            "forecast_week": [f"Week {17 + i // 7}" for i in range(horizon)],
            "model": best_model,
            "forecast_orders": np.round(fut_pred, 1),
            "lower_95": np.round(np.maximum(0.0, fut_pred - 1.96 * fut_std), 1),
            "upper_95": np.round(fut_pred + 1.96 * fut_std, 1),
            "lower_80": np.round(np.maximum(0.0, fut_pred - 1.28 * fut_std), 1),
            "upper_80": np.round(fut_pred + 1.28 * fut_std, 1),
        }
    )

    # Weekly aggregated forecast summary
    weekly_fc = (
        forecast_df.groupby("forecast_week", as_index=False)
        .agg(
            start_date=("date", "min"),
            end_date=("date", "max"),
            forecast_orders=("forecast_orders", "sum"),
            lower_95=("lower_95", "sum"),
            upper_95=("upper_95", "sum"),
        )
    )
    weekly_fc["forecast_orders"] = weekly_fc["forecast_orders"].round(0).astype(int)
    weekly_fc["lower_95"] = weekly_fc["lower_95"].round(0).astype(int)
    weekly_fc["upper_95"] = weekly_fc["upper_95"].round(0).astype(int)

    # Save
    daily.to_csv(out_dir / "forecast_daily_history.csv", index=False)
    eval_df.to_csv(out_dir / "forecast_eval.csv", index=False)
    holdout_df.to_csv(out_dir / "forecast_holdout_preds.csv", index=False)
    forecast_df.to_csv(out_dir / "forecast_next_4w.csv", index=False)
    weekly_fc.to_csv(out_dir / "forecast_next_4w_weekly.csv", index=False)

    return {
        "history": daily,
        "eval": eval_df,
        "holdout": holdout_df,
        "forecast": forecast_df,
        "weekly_forecast": weekly_fc,
    }
