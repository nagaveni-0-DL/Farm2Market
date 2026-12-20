"""HTTP adapter for the harvest recommendation service."""

from flask import Blueprint, current_app, request
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from backend.services.harvest_service import InvalidHarvest, analyze_harvest

harvest = Blueprint("harvest", __name__)


@harvest.post("/analyze-harvest")
def analyze():
    if not request.is_json:
        raise UnsupportedMediaType("Expected application/json.")
    try:
        payload = request.get_json()
    except (BadRequest, RecursionError) as exc:
        raise BadRequest("Malformed JSON.") from exc
    try:
        result = analyze_harvest(payload, data_dir=current_app.config["DATA_DIR"],
                                 model_path=current_app.config["MODEL_PATH"])
    except InvalidHarvest as exc:
        raise BadRequest(str(exc)) from exc

    # Reject non-finite results before sending any part of the recommendation.
    return current_app.response_class(current_app.json.dumps(result, allow_nan=False),
                                      mimetype="application/json")
