import math

import pandas as pd
from werkzeug.exceptions import BadRequest, ServiceUnavailable

from backend.services.data_service import market_name
from ml import predict
from ml.preprocessing import validate_data


def model_status(path):
    try:
        predict.load_model(path)
        state = "available"
    except FileNotFoundError:
        state = "missing"
    except predict.ModelLoadError:
        state = "unloadable"
    return {
        "available": state == "available",
        "status": state,
        "algorithm": "RandomForestRegressor",
        "synthetic_data": True,
    }


def estimate(record, path):
    if not isinstance(record, dict):
        raise BadRequest("Expected a JSON object.")
    try:
        inputs = validate_data(pd.DataFrame([record]), training=False)
    except (TypeError, ValueError, OverflowError) as exc:
        raise BadRequest("Invalid or missing prediction fields. Omit demand_kg.") from exc
    if record["market"] != market_name(inputs.at[0, "market_id"]):
        raise BadRequest("Market name does not match market_id.")
    if record["season"] != inputs.at[0, "season"]:
        raise BadRequest("Use the exact season label.")

    try:
        kg = predict.predict_demand(record, model_path=path)
    except FileNotFoundError as exc:
        raise ServiceUnavailable("Demand model is missing.") from exc
    except predict.ModelLoadError as exc:
        raise ServiceUnavailable("Demand model cannot be loaded.") from exc
    if not math.isfinite(kg) or kg < 0:
        raise RuntimeError("Invalid model output")
    return {"predicted_demand_kg": kg, "synthetic_data": True}
