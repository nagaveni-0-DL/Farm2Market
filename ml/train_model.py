"""Run from the repository root with python -m ml.train_model."""

from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.pipeline import Pipeline

from ml.evaluate import evaluate, print_results
from ml.preprocessing import IDS, INPUTS, TARGET, make_preprocessor, validate_data

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "synthetic_demand.csv"
MODEL_PATH = ROOT / "ml" / "models" / "demand.joblib"


def chronological_split(data):
    """Reserve the latest 20% of unique dates, rounding test days up."""
    ordered = data.sort_values("date")
    dates = ordered["date"].unique()
    if len(dates) < 2:
        raise ValueError("Training requires at least two distinct dates")
    cutoff = dates[len(dates) * 4 // 5]
    return ordered[ordered.date < cutoff], ordered[ordered.date >= cutoff]


def train_model(frame, model_path=MODEL_PATH):
    train, test = chronological_split(validate_data(frame))
    pipeline = Pipeline([
        ("preprocess", make_preprocessor()),
        ("forest", RandomForestRegressor(random_state=42)),
    ])
    pipeline.fit(train[INPUTS], train[TARGET])
    predictions = pipeline.predict(test[INPUTS])
    metrics = evaluate(test[TARGET], predictions)

    path = Path(model_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, path)
    return pipeline, metrics


if __name__ == "__main__":
    if not DATA_PATH.is_file():
        raise SystemExit(f"Waiting for the synthetic dataset at {DATA_PATH}")
    frame = pd.read_csv(DATA_PATH, dtype={name: str for name in IDS})
    _, results = train_model(frame)
    print_results(results)
    print(f"Saved pipeline to {MODEL_PATH}")
