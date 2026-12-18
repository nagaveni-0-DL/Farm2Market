from flask import Blueprint, current_app, request
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from backend.services.prediction_service import estimate, model_status

prediction = Blueprint("prediction", __name__)


@prediction.get("/model/status")
def status():
    return model_status(current_app.config["MODEL_PATH"])


@prediction.post("/predict")
def predict():
    if not request.is_json:
        raise UnsupportedMediaType("Expected application/json.")
    try:
        record = request.get_json()
    except BadRequest as exc:
        raise BadRequest("Malformed JSON.") from exc
    return estimate(record, current_app.config["MODEL_PATH"])
