"""Estimate demand from one record using a trusted local pipeline."""

from collections.abc import Mapping

import joblib
import pandas as pd

from ml.preprocessing import validate_data
from ml.train_model import MODEL_PATH


def predict_demand(record, model_path=MODEL_PATH):
    """Return kilograms. Supply all dataset fields except demand_kg."""
    if not isinstance(record, Mapping):
        raise ValueError("Expected a single prediction record")
    inputs = validate_data(pd.DataFrame([record]), training=False)
    pipeline = joblib.load(model_path)
    return float(pipeline.predict(inputs)[0])
