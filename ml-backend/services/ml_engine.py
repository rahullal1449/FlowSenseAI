"""Explainable menstrual cycle prediction and evaluation ML engine."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

from config import get_settings
from database.serializers import utc_now

MODEL_VERSION = "2.0.0"
DISCLAIMER = (
    "Cycle predictions are statistical or machine-learning estimates derived from logged history. "
    "They are not medically validated for contraception, fertility planning, or clinical diagnosis."
)


def _build_lag_dataframe(lengths: list[int], lag_order: int = 2) -> pd.DataFrame:
    """Create supervised lag and rolling summary features without data leakage."""
    rows: list[dict[str, float]] = []
    for idx in range(lag_order, len(lengths)):
        history = lengths[:idx]
        window = history[-3:]
        row: dict[str, float] = {
            "lag_1": float(lengths[idx - 1]),
            "lag_2": float(lengths[idx - 2]) if lag_order >= 2 else float(lengths[idx - 1]),
            "rolling_mean_3": float(np.mean(window)),
            "rolling_std_3": float(np.std(window, ddof=0)),
            "step_index": float(idx),
            "target": float(lengths[idx]),
        }
        rows.append(row)
    return pd.DataFrame(rows)


def _confidence_tier(valid_count: int, std_days: Optional[float], margin_days: int) -> str:
    if valid_count < 3 or (std_days is not None and std_days > 6.0) or margin_days >= 6:
        return "low"
    if valid_count >= 6 and std_days is not None and std_days <= 3.0:
        return "good"
    return "moderate"


def run_cycle_prediction(
    last_period_start: Optional[date],
    valid_cycle_lengths: list[int],
    allow_ml: bool = True,
    persist_model_artifact: bool = False,
) -> dict[str, Any]:
    """Predict next cycle date, windows, evaluation metrics, and uncertainty."""
    now_iso = utc_now().isoformat()
    valid_count = len(valid_cycle_lengths)

    if last_period_start is None:
        return {
            "status": "insufficient_data",
            "predicted_period_date": None,
            "predicted_date_range": None,
            "estimated_ovulation_window": None,
            "estimated_fertile_window": None,
            "predicted_cycle_length_days": None,
            "prediction_method": "none",
            "model_version": MODEL_VERSION,
            "evaluation_metrics": {"evaluated": False, "reason": "No period start date logged."},
            "uncertainty_information": {
                "margin_days": None,
                "confidence_tier": "none",
                "explanation": "Log at least two period start dates to generate a personalized cycle estimate.",
            },
            "data_sufficiency": {
                "valid_intervals": 0,
                "minimum_for_baseline": 1,
                "minimum_for_ml": 4,
                "ready_for_ml": False,
            },
            "disclaimer": DISCLAIMER,
            "generated_at": now_iso,
        }

    if valid_count == 0:
        return {
            "status": "insufficient_data",
            "predicted_period_date": None,
            "predicted_date_range": None,
            "estimated_ovulation_window": None,
            "estimated_fertile_window": None,
            "predicted_cycle_length_days": None,
            "prediction_method": "none",
            "model_version": MODEL_VERSION,
            "evaluation_metrics": {
                "evaluated": False,
                "reason": "At least 1 completed cycle interval (2 period start dates) is needed before predicting without assuming a fixed 28-day cycle.",
            },
            "uncertainty_information": {
                "margin_days": None,
                "confidence_tier": "none",
                "explanation": "Only one period start date is available. FlowSenseAI does not assume a default 28-day cycle.",
            },
            "data_sufficiency": {
                "valid_intervals": 0,
                "minimum_for_baseline": 1,
                "minimum_for_ml": 4,
                "ready_for_ml": False,
            },
            "disclaimer": DISCLAIMER,
            "generated_at": now_iso,
        }

    arr = np.array(valid_cycle_lengths, dtype=float)
    mean_len = float(np.mean(arr))
    std_len = float(np.std(arr, ddof=1)) if valid_count >= 2 else None

    # Default statistical baseline (recency-weighted when >= 2 intervals)
    if valid_count == 1:
        baseline_pred = float(arr[0])
    else:
        weights = np.arange(1, valid_count + 1, dtype=float)
        baseline_pred = float(np.average(arr, weights=weights))

    chosen_method = "statistical_weighted_baseline"
    chosen_algorithm = "Weighted Moving Average"
    predicted_length = baseline_pred
    eval_metrics: dict[str, Any] = {
        "evaluated": False,
        "reason": f"Need at least 4 valid cycle intervals for ML train/test evaluation (currently {valid_count}).",
        "baseline_mae": None,
        "baseline_rmse": None,
        "model_mae": None,
        "model_rmse": None,
    }
    artifact_info: Optional[dict[str, Any]] = None

    if allow_ml and valid_count >= 4:
        lag_order = 2 if valid_count >= 5 else 1
        df = _build_lag_dataframe(valid_cycle_lengths, lag_order=lag_order)
        feature_cols = ["lag_1", "lag_2", "rolling_mean_3", "rolling_std_3", "step_index"]
        X = df[feature_cols].to_numpy()
        y = df["target"].to_numpy()

        if len(X) >= 3:
            test_size = max(1, min(3, len(X) // 3))
            split_idx = len(X) - test_size
            X_train, X_test = X[:split_idx], X[split_idx:]
            y_train, y_test = y[:split_idx], y[split_idx:]

            baseline_preds = np.full_like(y_test, fill_value=float(np.mean(y_train)), dtype=float)
            baseline_mae = float(mean_absolute_error(y_test, baseline_preds))
            baseline_rmse = float(root_mean_squared_error(y_test, baseline_preds))

            candidates: list[tuple[str, str, Any, float, float]] = []

            lr = LinearRegression()
            lr.fit(X_train, y_train)
            lr_preds = lr.predict(X_test)
            candidates.append(
                (
                    "linear_regression",
                    "LinearRegression",
                    lr,
                    float(mean_absolute_error(y_test, lr_preds)),
                    float(root_mean_squared_error(y_test, lr_preds)),
                )
            )

            if len(X_train) >= 4:
                rf = RandomForestRegressor(n_estimators=50, max_depth=4, random_state=42)
                rf.fit(X_train, y_train)
                rf_preds = rf.predict(X_test)
                candidates.append(
                    (
                        "random_forest_regressor",
                        "RandomForestRegressor",
                        rf,
                        float(mean_absolute_error(y_test, rf_preds)),
                        float(root_mean_squared_error(y_test, rf_preds)),
                    )
                )

            best_method, best_algo, best_estimator, best_mae, best_rmse = min(
                candidates, key=lambda item: (item[3], item[4])
            )

            eval_metrics = {
                "evaluated": True,
                "train_samples": int(len(X_train)),
                "test_samples": int(len(X_test)),
                "baseline_mae": round(baseline_mae, 2),
                "baseline_rmse": round(baseline_rmse, 2),
                "model_mae": round(best_mae, 2),
                "model_rmse": round(best_rmse, 2),
                "candidate_comparison": [
                    {
                        "method": c[0],
                        "mae": round(c[3], 2),
                        "rmse": round(c[4], 2),
                    }
                    for c in candidates
                ],
            }

            # Only adopt ML model over statistical baseline if it does not degrade holdout MAE
            if best_mae <= baseline_mae + 0.25:
                best_estimator.fit(X, y)
                last_window = valid_cycle_lengths[-3:]
                next_features = np.array(
                    [
                        [
                            float(valid_cycle_lengths[-1]),
                            float(valid_cycle_lengths[-2]) if len(valid_cycle_lengths) >= 2 else float(valid_cycle_lengths[-1]),
                            float(np.mean(last_window)),
                            float(np.std(last_window, ddof=0)),
                            float(valid_count),
                        ]
                    ]
                )
                raw_pred = float(best_estimator.predict(next_features)[0])
                # Guard against unrealistic linear extrapolation
                predicted_length = float(np.clip(raw_pred, max(15.0, mean_len - 10.0), min(90.0, mean_len + 10.0)))
                chosen_method = best_method
                chosen_algorithm = best_algo

                if persist_model_artifact:
                    model_dir: Path = get_settings().model_dir
                    model_dir.mkdir(parents=True, exist_ok=True)
                    artifact_path = model_dir / "cycle_predictor_latest.joblib"
                    joblib.dump(
                        {"algorithm": best_algo, "model": best_estimator, "version": MODEL_VERSION},
                        artifact_path,
                    )
                    artifact_info = {
                        "model_name": "flowsense_cycle_regressor",
                        "model_version": MODEL_VERSION,
                        "algorithm": best_algo,
                        "evaluation_metrics": eval_metrics,
                        "training_data_description": f"Aggregated lag features ({lag_order}-lag) across {valid_count} interval samples (no PII stored).",
                    }
            else:
                eval_metrics["selected_fallback"] = (
                    "Statistical baseline retained because holdout MAE was lower than ML candidate."
                )

    rounded_days = int(round(predicted_length))
    predicted_date = last_period_start + timedelta(days=rounded_days)

    # Calculate uncertainty margin from empirical error & cycle variability
    if valid_count == 1:
        margin_days = 4
    else:
        spread_component = (std_len or 2.0) * 1.1
        mae_component = float(eval_metrics.get("model_mae") or 0.0)
        margin_days = int(max(2, min(10, round(max(spread_component, mae_component, 2.0)))))

    range_start = predicted_date - timedelta(days=margin_days)
    range_end = predicted_date + timedelta(days=margin_days)

    # Estimated ovulation (~14 days before predicted next period) and fertile window
    ovulation_center = predicted_date - timedelta(days=14)
    ovulation_window = {
        "start": (ovulation_center - timedelta(days=1)).isoformat(),
        "end": (ovulation_center + timedelta(days=1)).isoformat(),
    }
    fertile_window = {
        "start": (ovulation_center - timedelta(days=5)).isoformat(),
        "end": (ovulation_center + timedelta(days=1)).isoformat(),
    }

    tier = _confidence_tier(valid_count, std_len, margin_days)
    if std_len is None:
        explanation = (
            f"Based on 1 completed cycle interval ({valid_cycle_lengths[0]} days). "
            f"Uncertainty window is +/-{margin_days} days until more history is logged."
        )
    else:
        explanation = (
            f"Derived from {valid_count} valid cycle intervals (mean {round(mean_len, 1)} days, "
            f"std dev {round(std_len, 2)} days). Estimated date range spans +/-{margin_days} days."
        )

    status_label = "predicted" if chosen_method in {"linear_regression", "random_forest_regressor"} else "baseline_estimate"

    result = {
        "status": status_label,
        "predicted_period_date": predicted_date.isoformat(),
        "predicted_date_range": {
            "start": range_start.isoformat(),
            "end": range_end.isoformat(),
        },
        "estimated_ovulation_window": ovulation_window,
        "estimated_fertile_window": fertile_window,
        "predicted_cycle_length_days": round(predicted_length, 1),
        "prediction_method": chosen_method,
        "algorithm_name": chosen_algorithm,
        "model_version": MODEL_VERSION,
        "evaluation_metrics": eval_metrics,
        "uncertainty_information": {
            "margin_days": margin_days,
            "historical_std_days": round(std_len, 2) if std_len is not None else None,
            "confidence_tier": tier,
            "explanation": explanation,
        },
        "data_sufficiency": {
            "valid_intervals": valid_count,
            "minimum_for_baseline": 1,
            "minimum_for_ml": 4,
            "ready_for_ml": valid_count >= 4,
        },
        "disclaimer": DISCLAIMER,
        "generated_at": now_iso,
    }
    if artifact_info:
        result["_model_metadata"] = artifact_info
    return result
