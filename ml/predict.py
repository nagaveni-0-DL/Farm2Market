"""Estimate demand from one record using a trusted local pipeline."""

from collections.abc import Mapping

import joblib
import numpy as np
import pandas as pd

from ml.preprocessing import DEMAND_INPUTS, validate_data
from ml.train_model import MODEL_PATH


class ModelLoadError(Exception):
    """The local artifact is unreadable or incompatible."""


def load_model(model_path):
    try:
        model = joblib.load(model_path)
        if not callable(getattr(model, "predict", None)):
            raise ModelLoadError("Missing prediction interface")
        return model
    except FileNotFoundError:
        raise
    except Exception as exc:
        raise ModelLoadError("Cannot load demand model") from exc


def predict_demand(record, model_path=MODEL_PATH):
    """Return kilograms. Supply all dataset fields except demand_kg."""
    if not isinstance(record, Mapping):
        raise ValueError("Expected a single prediction record")
    return predict_batch([record], model_path)[0]


def predict_batch(records, model_path=MODEL_PATH):
    """Validate complete API inputs and predict in row order with one Model B load."""
    if not records or not all(isinstance(row, Mapping) for row in records):
        raise ValueError("Expected a nonempty list of prediction records")
    inputs = validate_data(pd.DataFrame(records), training=False)
    pipeline = load_model(model_path)
    # Keep the price field in the public contract only.
    try:
        predictions = np.asarray(pipeline.predict(inputs[DEMAND_INPUTS]), dtype=float)
    except Exception as exc:
        raise ModelLoadError("Incompatible demand model") from exc
    if predictions.shape != (len(inputs),) or not np.isfinite(predictions).all() or (predictions < 0).any():
        raise ModelLoadError("Invalid demand model output")
    return predictions.tolist()
