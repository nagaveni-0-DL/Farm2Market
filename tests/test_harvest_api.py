"""Exercise the Flask boundary with canonical data and the local Model B."""

import json
from decimal import Decimal
from shutil import copyfile
from unittest.mock import patch

import pytest

from backend.app import app
from ml.train_model import MODEL_PATH

URL = "/api/analyze-harvest"
BODY = dict(crop_id="C001", harvest_kg=10000, harvest_date="2026-10-05",
            remaining_shelf_life_days=3,
            farm=dict(district="Kolar", latitude=13.1367, longitude=78.1292))
live = pytest.mark.skipif(not MODEL_PATH.is_file(), reason="Requires local Model B")


@pytest.fixture
def client():
    return app.test_client()


@live
@pytest.mark.parametrize("kg,days,primary,buyers", [
    (10000, 3, "complete", "no_surplus"),
    (300000, 3, "partial", "recovered"),
    (400000, 3, "partial", "partial"),
    (10000, 0, "no_eligible_markets", "no_eligible_buyers"),
])
def test_analysis(client, kg, days, primary, buyers):
    response = client.post(URL, json=dict(BODY, harvest_kg=kg, remaining_shelf_life_days=days),
                           headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"
    data = json.loads(response.data, parse_float=Decimal)
    summary, surplus = data["combined_summary"], data["surplus"]
    assert data["synthetic_data"] is True and data["warnings"]
    assert summary["confirmed_sales"] is False
    assert data["status"] == primary and surplus["status"] == buyers
    assert len(surplus["ranked_buyers"]) == surplus["eligible_buyer_count"]
    assert len(data["ranked_markets"]) + len(data["excluded_markets"]) == 50
    if not days:
        assert len(surplus["excluded_buyers"]) == 25
    assert kg == (summary["primary_allocated_kg"] + summary["buyer_allocated_kg"]
                  + summary["final_unallocated_kg"])
    assert data["unallocated_kg"] == surplus["initial_surplus_kg"]
    for stage, field in [(data["greedy"], "primary_allocated_kg"), (surplus, "buyer_allocated_kg")]:
        assert sum(row["allocated_kg"] for row in stage["allocations"]) == summary[field]
    for name in ["gross_revenue", "transport_cost", "net_revenue"]:
        assert summary["combined_" + name] == data["greedy"]["total_" + name] + surplus["total_" + name]


@live
def test_overrides_and_regressions(client):
    for path in ["health", "crops", "markets", "model/status"]:
        assert client.get("/api/" + path).status_code == 200
    overrides = dict(price_per_kg=25, arrivals_kg=7500, demand_already_met_kg=10,
                     existing_capacity_usage_kg=200)
    result = client.post(URL, json=dict(BODY, market_ids=["M001"], market_inputs={"M001": overrides}))
    assert result.status_code == 200
    assert list(result.json["market_inputs"]) == ["M001"]
    info = result.json["market_inputs"]["M001"]
    assert set(info["sources"].values()) == {"user"}
    assert info["remaining_capacity_kg"] == info["daily_capacity_kg"] - 200
    single = client.post("/api/predict", json=dict(
        crop_id="C001", crop="Tomato", date=BODY["harvest_date"], month=10, season="Post-Monsoon",
        market_id="M001", market=info["market_name"], district="Kolar", price_per_kg=25, arrivals_kg=7500))
    assert single.status_code == 200
    assert single.json["predicted_demand_kg"] == info["predicted_demand_kg"]


@pytest.mark.parametrize("changes", [
    {"crop_id": "C999"}, {"harvest_kg": -1}, {"harvest_kg": True}, {"harvest_kg": 1.00001},
    {"harvest_kg": float("nan")}, {"harvest_kg": 10**400}, {"harvest_date": "2026-02-29"},
    {"farm": dict(BODY["farm"], latitude=91)}, {"farm": dict(BODY["farm"], longitude=-181)},
    {"remaining_shelf_life_days": 8}, {"remaining_shelf_life_days": -1},
    {"market_ids": ["M099"]}, {"market_ids": ["M001", "M001"]},
    {"market_inputs": {"M001": {"price_per_kg": float("inf")}}},
    {"market_inputs": {"M001": {"arrivals_kg": -1}}},
    {"market_inputs": {"M001": {"demand_kg": 10}}},
    {"market_ids": ["M002"], "market_inputs": {"M001": {}}},
])
def test_invalid_fields(client, changes):
    response = client.post(URL, json={**BODY, **changes})
    assert response.status_code == 400 and set(response.json) == {"error"}


@pytest.mark.parametrize("body,kind,status", [
    ("{}", "text/plain", 415), ("{", "application/json", 400),
    ("{}", "application/json", 400), ("null", "application/json", 400),
])
def test_body(client, body, kind, status):
    response = client.post(URL, data=body, content_type=kind)
    assert response.status_code == status and set(response.json) == {"error"}


def test_model_unavailable(client, tmp_path, monkeypatch):
    path = tmp_path / "private.joblib"
    monkeypatch.setitem(app.config, "MODEL_PATH", path)
    for content in [None, b"broken"]:
        if content:
            path.write_bytes(content)
        response = client.post(URL, json=BODY)
        assert response.status_code == 503 and "private" not in response.json["error"]


@pytest.mark.parametrize("filename", [
    "markets.json", "crops.json", "transport.json", "synthetic_demand.csv", "buyers.json",
])
def test_dataset_unavailable(client, filename, tmp_path, monkeypatch):
    for source in app.config["DATA_DIR"].iterdir():
        if source.suffix in {".json", ".csv"} and source.name != filename:
            copyfile(source, tmp_path / source.name)
    monkeypatch.setitem(app.config, "DATA_DIR", tmp_path)
    with patch("ml.predict.predict_batch", return_value=[0]):
        for content in [None, "broken"]:
            if content:
                (tmp_path / filename).write_text(content)
            response = client.post(URL, json=dict(BODY, market_ids=["M001"]))
            assert response.status_code == 503 and set(response.json) == {"error"}
            assert str(tmp_path) not in response.json["error"]


def test_internal_failures(client):
    with patch("backend.routes.harvest.analyze_harvest",
               side_effect=[ValueError("private path"), {"bad": float("inf")}]):
        for _ in range(2):
            response = client.post(URL, json=BODY)
            assert response.status_code == 500 and response.json == {"error": "Internal server error"}


def test_no_earlier_history(client):
    with patch("ml.predict.load_model"):
        response = client.post(URL, json=dict(BODY, harvest_date="2022-01-01", market_ids=["M001"]))
    assert response.status_code == 200
    assert response.json["status"] == "estimates_unavailable"
    assert response.json["market_inputs"]["M001"]["predicted_demand_kg"] is None
    assert response.json["excluded_markets"][0]["reasons"] == ["estimate_unavailable"]


def test_incompatible_pipeline(client):
    with patch("ml.predict.load_model") as load:
        load.return_value.predict.side_effect = ValueError("private estimator details")
        response = client.post(URL, json=BODY)
    assert response.status_code == 503 and "private" not in response.json["error"]
