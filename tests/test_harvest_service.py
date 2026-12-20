"""Service-level checks, including the local fitted pipeline when available."""

import json
from datetime import date
from decimal import Decimal
from unittest.mock import patch

import pytest
from werkzeug.exceptions import ServiceUnavailable

from backend.allocation import allocate_harvest_fixed, allocate_harvest_greedy, rank_markets
from backend.services import data_service, harvest_service
from backend.services.harvest_service import analyze_harvest
from backend.services.market_estimates import historical_inputs
from ml import predict
from ml.train_model import MODEL_PATH

LIVE = pytest.mark.skipif(not MODEL_PATH.is_file(), reason="Requires ignored Model B artifact")
BASE = dict(crop_id="C001", harvest_kg=10000, harvest_date="2026-10-05",
            farm=dict(latitude=13.1367, longitude=78.1292, district="Kolar"),
            remaining_shelf_life_days=3)


def decimal(value):
    return Decimal(str(value))


def assert_balance(result):
    for strategy in ("fixed", "greedy"):
        summary = result[strategy]
        shipped = sum(decimal(row["allocated_kg"]) for row in summary["allocations"])
        assert shipped == decimal(summary["total_allocated_kg"])
        assert shipped + decimal(summary["unallocated_kg"]) == decimal(summary["harvest_kg"])
        for row in summary["allocations"]:
            assert 0 <= row["allocated_kg"] <= min(row["demand_kg"], row["capacity_kg"])
    assert result["surplus_input"]["unallocated_kg"] == result["greedy"]["unallocated_kg"]


def test_precision_without_model():
    rows = [dict(market_id=k, capacity_kg=5, demand_kg=5, distance_km=1,
                 price_per_kg=20, cost_per_kg_per_km=0.01) for k in ("C", "B", "A")]
    for allocate in (allocate_harvest_fixed, allocate_harvest_greedy):
        for bad in (0.00012, -1, True, float("inf")):
            with pytest.raises(ValueError):
                allocate(bad, rows)
    result = allocate_harvest_fixed(2, rows)
    assert [r["allocated_kg"] for r in result["allocations"]] == [0.6666, 0.6667, 0.6667]
    rows[0]["capacity_kg"] = 0.00009
    rows[1]["demand_kg"] = 0.12349
    fixed = allocate_harvest_fixed(1, rows, {"C": 2, "B": 1, "A": 1})
    assert [r["allocated_kg"] for r in fixed["allocations"]] == [0, 0.1234, 0.25]
    assert fixed["unallocated_kg"] == 0.6266
    greedy = allocate_harvest_greedy(1, rows)
    assert [r["allocated_kg"] for r in greedy["allocations"]] == [0, 0.1234, 0.8766]


@pytest.mark.parametrize("level,rows", [
    (1, ["2025-10-01,M001,Kolar,Post-Monsoon"]),
    (2, ["2025-05-01,M001,Kolar,Summer"]),
    (3, ["2025-10-01,M002,Kolar,Post-Monsoon"]),
    (4, ["2025-05-01,M002,Kolar,Summer"]),
    (5, ["2025-05-01,M011,Bengaluru,Summer"]),
])
def test_median_scope_and_cutoff(tmp_path, monkeypatch, level, rows):
    monkeypatch.setattr(data_service, "DATA_DIR", tmp_path)
    # No target column. Same-day and future records cannot influence the medians.
    content = "date,market_id,district,season,crop_id,price_per_kg,arrivals_kg\n"
    content += rows[0] + ",C001,10,1000\n"
    content += rows[0].replace("2025", "2024") + ",C001,30,2000\n"
    content += "2026-10-05,M001,Kolar,Post-Monsoon,C001,99,9999\n"
    content += "2026-10-06,M001,Kolar,Post-Monsoon,C001,99,9999\n"
    content += "2024-10-06,M001,Kolar,Post-Monsoon,C002,99,9999\n"
    (tmp_path / "synthetic_demand.csv").write_text(content)
    markets = [dict(market_id="M001", district="Kolar")]
    info = historical_inputs("C001", date(2026, 10, 5), markets)["M001"]
    assert info["fallback_level"] == level
    assert info["sample_count"] == 2
    assert (info["price_per_kg"], info["arrivals_kg"]) == (20, 1500)
    assert historical_inputs("C003", date(2026, 10, 5), markets)["M001"]["source"] == "unavailable"


@pytest.mark.parametrize("change", [
    {"market_id": "M050"}, {"average_speed_kmph": 0}, {"average_speed_kmph": float("inf")},
    {"cost_per_kg_per_km": -1}, {"cost_per_kg_per_km": True}, {"cost_per_kg_per_km": float("nan")},
])
def test_transport_profiles(tmp_path, monkeypatch, change):
    monkeypatch.setattr(data_service, "DATA_DIR", tmp_path)
    path = tmp_path / "transport.json"
    profile = dict(market_id="M001", cost_per_kg_per_km=0, average_speed_kmph=40)
    for records in ([], [profile, profile], [dict(profile, **change)]):
        path.write_text(json.dumps(records))
        with pytest.raises(ServiceUnavailable):
            data_service.load_transport({"M001"}, ["M001"])
    path.write_text(json.dumps([profile]))
    assert data_service.load_transport({"M001"}, ["M001"]) == [profile]


@pytest.mark.parametrize("change", [
    dict(harvest_kg=1.23456), dict(remaining_shelf_life_days=8), dict(harvest_date="2026-02-30"),
    dict(market_ids=["M001", "M001"]), dict(market_ids=["M099"]), dict(crop_id="C099"),
    dict(market_inputs={"M001": {"demand_kg": 500}}),
    dict(market_inputs={"M001": {"existing_capacity_usage_kg": -1}}),
    dict(farm=dict(BASE["farm"], longitude=200)),
])
def test_invalid_request(change):
    with pytest.raises(ValueError):
        analyze_harvest(dict(BASE, **change))


def test_missing_resources(monkeypatch, tmp_path):
    monkeypatch.setattr(harvest_service, "MODEL_PATH", tmp_path / "missing.joblib")
    with pytest.raises(ServiceUnavailable, match="model is missing"):
        analyze_harvest(BASE)
    monkeypatch.setattr(data_service, "DATA_DIR", tmp_path)
    with pytest.raises(ServiceUnavailable, match="catalogue"):
        analyze_harvest(BASE)
    with pytest.raises(ServiceUnavailable, match="history"):
        historical_inputs("C001", date.today(), [])
    with pytest.raises(ServiceUnavailable, match="Transport"):
        data_service.load_transport({"M001"}, ["M001"])


@LIVE
def test_all_markets_batch():
    with patch.object(predict, "load_model", wraps=predict.load_model) as load:
        result = analyze_harvest(BASE)
        load.assert_called_once_with(MODEL_PATH)
    json.dumps(result, allow_nan=False)
    assert len(result["ranked_markets"]) == len(result["market_inputs"]) == 50
    assert result["status"] == "complete"
    assert_balance(result)
    first = result["market_inputs"]["M001"]
    record = dict(crop_id="C001", crop="Tomato", date=BASE["harvest_date"], month=10,
                  season="Post-Monsoon", market_id="M001", market=first["market_name"],
                  district=first["district"], price_per_kg=first["price_per_kg"],
                  arrivals_kg=first["arrivals_kg"])
    assert first["predicted_demand_kg"] == pytest.approx(predict.predict_demand(record))
    pair = predict.predict_batch([record, dict(record, price_per_kg=0)])
    assert pair == pytest.approx([first["predicted_demand_kg"]] * 2)
    assert first["sources"]["existing_capacity_usage_kg"] == "assumed_zero"
    assert result["comparison"]["net_revenue_diff"] == pytest.approx(
        result["greedy"]["total_net_revenue"] - result["fixed"]["total_net_revenue"])


@LIVE
def test_commitments_overrides_and_handoff():
    options = {"M001": dict(price_per_kg=30, arrivals_kg=7200, demand_already_met_kg=100,
                            existing_capacity_usage_kg=35000.00001)}
    result = analyze_harvest(dict(BASE, market_ids=["M001"], market_inputs=options))
    info = result["market_inputs"]["M001"]
    assert info["source"] == "user" and info["sample_count"] == 0
    assert info["remaining_demand_kg"] == pytest.approx(info["predicted_demand_kg"] - 100, abs=0.0001)
    assert info["remaining_capacity_kg"] == 499.9999
    assert result["status"] == "partial"
    assert result["surplus_input"] == dict(crop_id="C001", crop_name="Tomato",
        harvest_date=BASE["harvest_date"], farm=BASE["farm"], remaining_shelf_life_days=3,
        unallocated_kg=9500.0001)
    assert_balance(result)


@LIVE
def test_filtering_before_normalization():
    inputs = {"M001": {"price_per_kg": 0}, "M002": {"demand_already_met_kg": 100000},
              "M003": {"existing_capacity_usage_kg": 100000}}
    result = analyze_harvest(dict(BASE, market_ids=[*inputs, "M004"], market_inputs=inputs))
    assert result["ranked_markets"] == analyze_harvest(dict(BASE, market_ids=["M004"]))["ranked_markets"]
    assert {x["market_id"]: x["reasons"] for x in result["excluded_markets"]} == {
        "M001": ["nonpositive_net_price"], "M002": ["no_remaining_demand"],
        "M003": ["no_remaining_capacity"]}
    assert result["market_inputs"]["M001"]["sources"]["arrivals_kg"] == "historical_synthetic"
    for strategy in ("fixed", "greedy"):
        assert [x["market_id"] for x in result[strategy]["allocations"]] == ["M004"]


@LIVE
def test_unavailable_estimates_and_expired_markets():
    request = dict(BASE, market_ids=["M001"], harvest_date="2023-01-01")
    missing = analyze_harvest(request)
    assert missing["status"] == "estimates_unavailable"
    assert missing["market_inputs"]["M001"]["predicted_demand_kg"] is None
    assert missing["excluded_markets"][0]["reasons"] == ["estimate_unavailable"]
    assert_balance(missing)
    expired = analyze_harvest(dict(request, remaining_shelf_life_days=0.001,
        market_inputs={"M001": {"price_per_kg": 30, "arrivals_kg": 7200}}))
    assert expired["status"] == "no_eligible_markets"
    assert expired["excluded_markets"][0]["reasons"] == ["shelf_life_exhausted"]
    assert expired["unallocated_kg"] == BASE["harvest_kg"]
    assert_balance(expired)


def test_exact_travel_and_net_boundaries(monkeypatch):
    # 24 km at 1 km/h consumes one day. Freight is exactly 24 INR/kg.
    monkeypatch.setattr("backend.allocation.market_ranking.calculate_haversine_distance",
                        lambda *args: 24.0)
    for days in (0, 1):
        excluded = []
        ranked = rank_markets(
            13, 78, "C001",
            [dict(market_id="M001", market_name="Kolar Market 1", district="Kolar",
                  latitude=13, longitude=78, capacity_kg=10)],
            [dict(market_id="M001", cost_per_kg_per_km=1, average_speed_kmph=1)],
            [dict(market_id="M001", crop_id="C001", price_per_kg=24, demand_kg=10)],
            dict(crop_id="C001", shelf_life_days=days), exclusions=excluded,
        )
        assert ranked == []
        assert excluded[0]["reasons"] == ["shelf_life_exhausted", "nonpositive_net_price"]
