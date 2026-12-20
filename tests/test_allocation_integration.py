"""Phase 5A checks. Prices and arrivals below are scenario inputs, not live data."""

import csv
import json
import math
from pathlib import Path

import pytest

from backend.allocation import (
    allocate_harvest_fixed,
    allocate_harvest_greedy,
    calculate_haversine_distance,
    calculate_transport_cost,
    calculate_travel_time_hours,
    rank_markets,
)
from backend.services.data_service import read_catalogue
from ml.predict import predict_demand
from ml.train_model import MODEL_PATH

DATA = Path(__file__).resolve().parents[1] / "data"
FARM = (13.1367, 78.1292)
# INR/kg and expected crop arrivals in kg on 2026-10-05.
ASSUMPTIONS = {"M001": (30, 7200), "M011": (34, 8000), "M021": (32, 6500)}


@pytest.fixture(scope="module")
def catalogues():
    crops = read_catalogue(DATA, "crops")
    markets = read_catalogue(DATA, "markets")
    transport = json.loads((DATA / "transport.json").read_text(encoding="utf-8"))
    return crops, markets, transport


def test_historical_input_compatibility(catalogues):
    """Schema check only. Historical averages are not forecasts."""
    crops, markets, transport = catalogues
    with (DATA / "synthetic_demand.csv").open(encoding="utf-8", newline="") as file:
        history = list(csv.DictReader(file))
    ids = {m["market_id"] for m in markets}
    assert len(ids) == len(transport) == 50
    assert ids == {t["market_id"] for t in transport}
    for crop in crops:
        ranked = rank_markets(*FARM, crop["crop_id"], markets, transport, history, crop)
        assert {row["market_id"] for row in ranked} == ids
        for row in ranked:
            assert 0 <= row["ranking_score"] <= 1
            assert row["travel_time_hours"] == round(row["distance_km"] / row["average_speed_kmph"], 4)
            assert row["unit_transport_cost"] == round(row["distance_km"] * row["cost_per_kg_per_km"], 4)


@pytest.fixture(scope="module")
def candidates(catalogues):
    if not MODEL_PATH.is_file():
        pytest.skip("Local Phase 4B pipeline required for actual prediction scenarios")
    crops, markets, transport = catalogues
    crop = next(c for c in crops if c["crop_id"] == "C001")
    selected = [m for m in markets if m["market_id"] in ASSUMPTIONS]
    records = []
    for market in selected:
        price, arrivals = ASSUMPTIONS[market["market_id"]]
        record = dict(
            date="2026-10-05", month=10, season="Post-Monsoon",
            crop_id=crop["crop_id"], crop=crop["crop_name"], district=market["district"],
            market_id=market["market_id"], market=market["market_name"],
            price_per_kg=price, arrivals_kg=arrivals,
        )
        prediction = predict_demand(record)
        assert math.isfinite(prediction) and prediction > 0
        records.append(dict(record, demand_kg=prediction))
    return selected, transport, records, dict(crop, shelf_life_days=3)


def rank(candidates):
    return rank_markets(*FARM, "C001", *candidates)


def check_totals(result, ranked):
    assert len(result["allocations"]) == len(ranked)
    allocated = gross = cost = 0
    for item, market in zip(result["allocations"], ranked):
        assert item["market_id"] == market["market_id"]
        qty = item["allocated_kg"]
        assert 0 <= qty <= min(market["capacity_kg"], market["demand_kg"])
        allocated += qty
        freight = round(qty * market["distance_km"] * market["cost_per_kg_per_km"], 4)
        revenue = round(qty * market["price_per_kg"], 4)
        assert item["transport_cost"] == freight
        assert item["gross_revenue"] == revenue
        assert item["net_revenue"] == round(revenue - freight, 4)
        gross += revenue
        cost += freight
    assert round(allocated, 4) == result["total_allocated_kg"]
    assert round(allocated + result["unallocated_kg"], 4) == result["harvest_kg"]
    assert round(gross, 4) == result["total_gross_revenue"]
    assert round(cost, 4) == result["total_transport_cost"]
    assert round(gross - cost, 4) == result["total_net_revenue"]
    print(result)


@pytest.mark.parametrize("quantity", [0, 1000, 10000, 30000])
def test_predicted_competing_markets(candidates, quantity):
    ranked = rank(candidates)
    if quantity == 10000:
        print(ranked)
    assert len(ranked) == 3
    assert [r["ranking_score"] for r in ranked] == sorted(
        (r["ranking_score"] for r in ranked), reverse=True
    )
    result = allocate_harvest_greedy(quantity, ranked)
    check_totals(result, ranked)
    remaining = quantity
    for item, market in zip(result["allocations"], ranked):
        expected = min(remaining, market["demand_kg"], market["capacity_kg"])
        assert item["allocated_kg"] == round(expected, 4)
        remaining = round(remaining - expected, 4)
    assert (remaining > 0) == (quantity == 30000)


def test_limited_remaining_capacity(candidates):
    markets, profiles, records, crop = candidates
    # Explicit hypothetical free space after other commitments, in memory only.
    limited = [dict(m, capacity_kg=100) for m in markets]
    ranked = rank((limited, profiles, records, crop))
    result = allocate_harvest_greedy(1000, ranked)
    check_totals(result, ranked)
    assert result["unallocated_kg"] == 700


def test_no_eligible_capacity(candidates):
    markets, profiles, records, crop = candidates
    full = [dict(m, capacity_kg=0) for m in markets]
    ranked = rank((full, profiles, records, crop))
    result = allocate_harvest_greedy(1000, ranked)
    check_totals(result, ranked)
    assert result["unallocated_kg"] == 1000
    with pytest.raises(ValueError, match="non-empty"):
        allocate_harvest_greedy(1000, [])


def test_missing_forecast_and_duplicate_market(candidates):
    markets, profiles, records, crop = candidates
    with pytest.raises(ValueError, match="Missing demand"):
        rank((markets, profiles, records[:-1], crop))
    top = rank(candidates)[0]
    with pytest.raises(ValueError, match="Duplicate"):
        allocate_harvest_greedy(1000, [top, top])


def test_transport_units_and_invalid_inputs():
    assert calculate_haversine_distance(0, 0, 0, 1) == round(math.pi * 6371 / 180, 4)
    assert calculate_transport_cost(25, 400, 0.025) == 250
    assert calculate_travel_time_hours(25, 40) == 0.625
    with pytest.raises(ValueError):
        calculate_haversine_distance(0, 181, 0, 0)
    for speed in (0, -1, math.nan, math.inf, True):
        with pytest.raises(ValueError):
            calculate_travel_time_hours(5, speed)
    with pytest.raises(ValueError):
        calculate_transport_cost(25, 400, -0.01)


def test_optional_loss_filter(candidates):
    markets, profiles, records, crop = candidates
    zero_prices = [dict(row, price_per_kg=0) for row in records]
    ranked = rank((markets, profiles, zero_prices, crop))
    assert allocate_harvest_greedy(1000, ranked)["total_net_revenue"] < 0
    skipped = allocate_harvest_greedy(1000, ranked, skip_unprofitable=True)
    assert skipped["unallocated_kg"] == 1000


def test_no_automatic_expiry_filter(candidates):
    markets, profiles, records, crop = candidates
    ranked = rank((markets, profiles, records, dict(crop, shelf_life_days=0.001)))
    assert all(row["freshness_score"] == 0 for row in ranked)
    assert allocate_harvest_greedy(1000, ranked)["total_allocated_kg"] == 1000


def test_fixed_rounding_conservation(candidates):
    result = allocate_harvest_fixed(2, rank(candidates))
    assert result["total_allocated_kg"] == 2
    assert result["unallocated_kg"] == 0
    assert sorted(row["allocated_kg"] for row in result["allocations"]) == [0.6666, 0.6667, 0.6667]


def test_greedy_rounding_conservation(candidates):
    # Two tiny free slots plus a third closed market. Forecasts are unchanged.
    markets, profiles, records, crop = candidates
    slots = [dict(m, capacity_kg=space) for m, space in zip(markets, [0.00006, 0.00006, 0])]
    ranked = rank((slots, profiles, records, crop))
    with pytest.raises(ValueError, match="four decimal"):
        allocate_harvest_greedy(0.00012, ranked)
    result = allocate_harvest_greedy(0.0001, ranked)
    assert result["total_allocated_kg"] == 0
    assert result["unallocated_kg"] == 0.0001
