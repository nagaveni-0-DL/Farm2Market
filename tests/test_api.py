import json

import pandas as pd
import pytest

from backend.app import app
from ml import predict
from ml.train_model import train_model

CROP = {"crop_id": "C001", "crop_name": "Tomato", "shelf_life_days": 7}
CROPS = [
    CROP,
    {"crop_id": "C002", "crop_name": "Onion", "shelf_life_days": 30},
    {"crop_id": "C003", "crop_name": "Potato", "shelf_life_days": 21},
]
MARKET = {
    "market_id": "M001", "market_name": "Kolar Market 1", "district": "Kolar",
    "latitude": 13.1, "longitude": 78.1, "capacity_kg": 1000,
}
REQUEST = {
    "date": "2026-01-01", "month": 1, "season": "Winter",
    "crop_id": "C001", "crop": "Tomato", "district": "Kolar",
    "market_id": "M001", "market": "Kolar Market 1",
    "price_per_kg": 20, "arrivals_kg": 100,
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "DATA_DIR", tmp_path)
    monkeypatch.setitem(app.config, "MODEL_PATH", tmp_path / "test.joblib")
    return app.test_client()


def test_health(client):
    assert client.get("/api/health").json == {"status": "ok", "project": "Farm2Market"}


def test_catalogues(client, tmp_path):
    other = dict(MARKET, market_id="M020", market_name="Bengaluru Market 10",
                 district="Bengaluru")
    (tmp_path / "crops.json").write_text(json.dumps(CROPS))
    (tmp_path / "markets.json").write_text(json.dumps([MARKET, other]))
    assert client.get("/api/crops").json == CROPS
    assert client.get("/api/markets").json == [MARKET, other]
    assert client.get("/api/markets?district=Kolar").json == [MARKET]
    assert client.get("/api/markets?district=mysuru").json == []


@pytest.mark.parametrize("kind", ["crops", "markets"])
def test_missing_catalogue(client, kind):
    response = client.get(f"/api/{kind}")
    assert response.status_code == 503
    assert set(response.json) == {"error"}


@pytest.mark.parametrize("kind,text", [
    ("crops", "{"), ("markets", "{}"), ("crops", "[{}]"),
    ("crops", json.dumps([CROP, CROP])),
    ("crops", json.dumps([dict(CROP, crop_name="Onion")])),
    ("crops", json.dumps([dict(CROP, shelf_life_days=5)])),
    ("crops", json.dumps([dict(CROPS[1], shelf_life_days=21)])),
    ("crops", json.dumps([dict(CROPS[2], shelf_life_days=30)])),
    ("markets", json.dumps([dict(MARKET, capacity_kg=-1)])),
    ("markets", json.dumps([dict(MARKET, market_name="Wrong")])),
])
def test_invalid_catalogue(client, tmp_path, kind, text):
    (tmp_path / f"{kind}.json").write_text(text)
    response = client.get(f"/api/{kind}")
    assert response.status_code == 503
    assert str(tmp_path) not in response.json["error"]


@pytest.mark.parametrize("state", ["missing", "unloadable"])
def test_unavailable_model(client, state):
    if state == "unloadable":
        app.config["MODEL_PATH"].write_bytes(b"invalid joblib")
    status = client.get("/api/model/status")
    assert status.status_code == 200
    assert status.json == {
        "available": False, "status": state, "synthetic_data": True,
        "algorithm": "RandomForestRegressor",
    }
    response = client.post("/api/predict", json=REQUEST)
    assert response.status_code == 503
    assert set(response.json) == {"error"}


@pytest.mark.parametrize("body", [
    {}, [], dict(REQUEST, demand_kg=0), dict(REQUEST, season="winter"),
    dict(REQUEST, market="Kolar Market 2"), dict(REQUEST, arrivals_kg=-1),
    dict(REQUEST, crop_id=1), dict(REQUEST, month=12),
    {key: value for key, value in REQUEST.items() if key != "price_per_kg"},
])
def test_invalid_input_before_model_load(client, body):
    response = client.post("/api/predict", json=body)
    assert response.status_code == 400
    assert set(response.json) == {"error"}


def test_content_errors(client):
    for content_type, code in [("application/json", 400), ("text/plain", 415)]:
        response = client.post("/api/predict", data="{", content_type=content_type)
        assert response.status_code == code
        assert set(response.json) == {"error"}


def test_real_temporary_pipeline(client):
    frame = pd.DataFrame([
        dict(REQUEST, date=f"2026-01-0{day}", demand_kg=50 + day)
        for day in range(1, 6)
    ])
    path = app.config["MODEL_PATH"]
    train_model(frame, path)
    assert client.get("/api/model/status").json["available"] is True
    response = client.post("/api/predict", json=REQUEST)
    assert response.status_code == 200
    assert response.json == {
        "predicted_demand_kg": predict.predict_demand(REQUEST, path),
        "synthetic_data": True,
    }
    changed = client.post("/api/predict", json=dict(REQUEST, price_per_kg=500))
    assert changed.json == response.json


def test_internal_error_redacted(client, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("private path")

    monkeypatch.setattr(predict, "predict_demand", fail)
    response = client.post("/api/predict", json=REQUEST)
    assert response.status_code == 500
    assert response.json == {"error": "Internal server error"}


def test_cors(client):
    origin = "http://localhost:5173"
    result = client.options("/api/predict", headers={
        "Origin": origin, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Content-Type",
    })
    assert result.headers["Access-Control-Allow-Origin"] == origin
    other = client.get("/api/health", headers={"Origin": "https://example.org"})
    assert "Access-Control-Allow-Origin" not in other.headers
