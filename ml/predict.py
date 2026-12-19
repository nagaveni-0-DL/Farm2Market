"""Estimate demand from one record using a trusted local pipeline."""

from collections.abc import Mapping

import joblib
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
    inputs = validate_data(pd.DataFrame([record]), training=False)
    pipeline = load_model(model_path)
    # Keep the price field in the public contract only.
    return float(pipeline.predict(inputs[DEMAND_INPUTS])[0])
