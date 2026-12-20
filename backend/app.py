from pathlib import Path

if __name__ == "__main__" and not __package__:
    # Preserve the existing "python backend/app.py" entry point.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flask import Flask
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from backend.routes.catalogue import catalogue
from backend.routes.harvest import harvest
from backend.routes.prediction import prediction
from ml.train_model import MODEL_PATH

app = Flask(__name__)
app.config.update(DATA_DIR=Path(__file__).resolve().parents[1] / "data",
                  MODEL_PATH=MODEL_PATH)
CORS(app, resources={r"/api/.*": {"origins": [
    "http://localhost:5173", "http://127.0.0.1:5173",
]}})
app.register_blueprint(catalogue, url_prefix="/api")
app.register_blueprint(harvest, url_prefix="/api")
app.register_blueprint(prediction, url_prefix="/api")


@app.errorhandler(HTTPException)
def http_error(error):
    response = error.get_response()
    response.data = app.json.dumps({"error": error.description})
    response.content_type = "application/json"
    return response


@app.errorhandler(Exception)
def unexpected_error(error):
    app.logger.exception("Unhandled API failure")
    return {"error": "Internal server error"}, 500


@app.get("/api/health")
def health():
    return {"status": "ok", "project": "Farm2Market"}


if __name__ == "__main__":
    app.run()
