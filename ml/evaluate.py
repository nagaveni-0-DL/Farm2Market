"""Metrics for the synthetic holdout only."""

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
