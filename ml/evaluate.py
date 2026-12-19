"""Training diagnostics and holdout metrics for synthetic demand."""

import json

import numpy as np
import pandas as pd

from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error


def evaluate(actual, predicted):
    # R² has no meaningful denominator for a constant or single-row holdout.
    r2 = r2_score(actual, predicted) if len(set(actual)) > 1 else None
    return {
        "MAE (kg)": mean_absolute_error(actual, predicted),
        "RMSE (kg)": root_mean_squared_error(actual, predicted),
        "R²": r2,
    }


def print_results(metrics):
    print("Synthetic-data performance on the chronological test set")
    for name, value in metrics.items():
        display = "undefined" if value is None else f"{value:.4f}"
        print(f"{name}: {display}")


def group_importance(weights):
    """Sum one-hot columns back to their original fields, matching IDs first."""
    grouped = {}
    for column, weight in weights.items():
        field = column.split("__", 1)[1]
        if column.startswith("categories__"):
            field = next(key for key in ("crop_id", "market_id", "crop", "market",
                                         "district", "season") if field.startswith(key + "_"))
        grouped[field] = grouped.get(field, 0.0) + float(weight)
    return dict(sorted(grouped.items(), key=lambda pair: -pair[1]))


def write_report(directory, results, timings, importance, partitions, params):
    directory.mkdir(parents=True, exist_ok=True)
    report = {"synthetic_data": True, "selected": "B", "parameters": params,
              "fit_seconds": timings, "training_mean_kg": float(results["train"]["mean"].iloc[0]),
              "importance": {key: group_importance(w) for key, w in importance.items()}}
    for name, values in results.items():
        dates = partitions[name]["date"]
        summary = {"rows": len(dates), "dates": dates.nunique(),
                   "first": str(dates.min().date()), "last": str(dates.max().date())}
        for label in ("mean", "A", "B"):
            prediction = values[label]
            if not np.isfinite(prediction).all() or (prediction < 0).any():
                raise ValueError("Invalid prediction")
            errors = values.actual - prediction
            summary[label] = {
                **evaluate(values.actual, prediction),
                "mean_residual_kg": float(errors.mean()),
                "residual_quantiles_kg": errors.quantile([0, .05, .25, .5, .75, .95, 1]).to_dict(),
                "absolute_error_p90_kg": float(errors.abs().quantile(.9)),
            }
        report[name] = summary

    pd.DataFrame(importance).to_csv(directory / "importance.csv", index_label="encoded_feature")
    results["test"].to_csv(directory / "holdout.csv", index_label="source_index")
    output = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)
    (directory / "metrics.json").write_text(output + "\n", encoding="utf-8")
    print("Synthetic data only")
    print(output)
