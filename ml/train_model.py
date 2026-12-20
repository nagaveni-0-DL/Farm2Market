"""Run from the repository root with python -m ml.train_model."""

from pathlib import Path
from time import perf_counter

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.pipeline import Pipeline

from ml.evaluate import evaluate, write_report
from ml.preprocessing import DEMAND_INPUTS, IDS, INPUTS, TARGET, make_preprocessor, validate_data

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "synthetic_demand.csv"
MODEL_PATH = ROOT / "ml" / "models" / "demand.joblib"
REPORT_DIR = ROOT / "reports" / "demand"


def chronological_split(data):
    """Reserve the latest 20% of unique dates, rounding test days up."""
    ordered = data.sort_values("date")
    dates = ordered["date"].unique()
    if len(dates) < 2:
        raise ValueError("Training requires at least two distinct dates")
    cutoff = dates[len(dates) * 4 // 5]
    return ordered[ordered.date < cutoff], ordered[ordered.date >= cutoff]


def build_pipeline(*, include_price):
    return Pipeline([
        ("preprocess", make_preprocessor(include_price=include_price)),
        ("forest", RandomForestRegressor(n_estimators=100, random_state=42)),
    ])


def save_pipeline(pipeline, model_path):
    path = Path(model_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, path)


def train_model(frame, model_path=MODEL_PATH):
    """Fit only the deployment configuration, also used for test fixtures."""
    train, test = chronological_split(validate_data(frame))
    pipeline = build_pipeline(include_price=False)
    pipeline.fit(train[DEMAND_INPUTS], train[TARGET])
    metrics = evaluate(test[TARGET], pipeline.predict(test[DEMAND_INPUTS]))
    save_pipeline(pipeline, model_path)
    return pipeline, metrics


def compare_models(frame, model_path=MODEL_PATH, report_dir=REPORT_DIR):
    train, test = chronological_split(validate_data(frame))
    partitions = {"train": train, "test": test}
    mean = float(train[TARGET].mean())
    results = {name: pd.DataFrame({"actual": part[TARGET], "mean": mean})
               for name, part in partitions.items()}
    timings = {}
    importance = {}
    fitted = {}
    for label, features in [("A", INPUTS), ("B", DEMAND_INPUTS)]:
        pipeline = build_pipeline(include_price=label == "A")
        start = perf_counter()
        pipeline.fit(train[features], train[TARGET])
        timings[label] = perf_counter() - start
        fitted[label] = pipeline
        for name, part in partitions.items():
            results[name][label] = pipeline.predict(part[features])
        names = pipeline["preprocess"]["columns"].get_feature_names_out()
        importance[label] = dict(zip(names, pipeline["forest"].feature_importances_))

    write_report(report_dir, results, timings, importance, partitions,
                 fitted["B"]["forest"].get_params())
    # Preselected to avoid the shortage-derived price signal, regardless of scores.
    save_pipeline(fitted["B"], model_path)


if __name__ == "__main__":
    if not DATA_PATH.is_file():
        raise SystemExit(f"Waiting for the synthetic dataset at {DATA_PATH}")
    frame = pd.read_csv(DATA_PATH, dtype={name: str for name in IDS})
    compare_models(frame)
    print(f"Saved pipeline to {MODEL_PATH}")
