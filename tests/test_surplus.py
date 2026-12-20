"""Buyer tests use the canonical catalogue or isolated copies of existing rows."""

import json
from decimal import Decimal
from unittest.mock import patch

import pytest
from werkzeug.exceptions import ServiceUnavailable

from backend.services import data_service
from backend.services.harvest_service import analyze_harvest
from backend.services.surplus_service import SurplusConfig, analyze_surplus
from ml.train_model import MODEL_PATH


BASE = dict(crop_id="C001", harvest_date="2026-10-05", remaining_shelf_life_days=3,
            farm=dict(latitude=13.1367, longitude=78.1292, district="Kolar"))
HANDOFF = dict(BASE, crop_name="Tomato", unallocated_kg=2)


@pytest.fixture
def buyers():
    return data_service.read_catalogue(data_service.DATA_DIR, "buyers")


@pytest.fixture
def profiles():
    markets = data_service.read_catalogue(data_service.DATA_DIR, "markets")
    ids = {m["market_id"] for m in markets}
    return data_service.load_transport(ids, ids)


@pytest.mark.parametrize("field,value", [
    ("buyer_id", "B000"), ("buyer_id", 1), ("buyer_name", " "),
    ("buyer_type", "Unknown"), ("district", "Unknown"), ("accepted_crop_ids", []),
    ("accepted_crop_ids", ["C001", "C001"]), ("accepted_crop_ids", ["C099"]),
    ("accepted_crop_ids", "C001"), ("latitude", -91), ("longitude", 181),
    ("price_per_kg", -1), ("price_per_kg", True), ("price_per_kg", float("nan")),
    ("capacity_kg", -1), ("capacity_kg", float("inf")), ("capacity_kg", "10"),
])
def test_invalid_buyer(buyers, field, value):
    with pytest.raises((TypeError, ValueError)):
        data_service.validate_row(dict(buyers[0], **{field: value}), "buyers")


def test_catalogue_and_duplicate_ids(buyers):
    assert len(buyers) == 25
    assert {row["buyer_type"] for row in buyers} == {"Restaurant", "Wholesaler", "Processing Unit"}
    with patch.object(data_service.json, "loads", return_value=[buyers[0], buyers[0]]):
        with pytest.raises(ServiceUnavailable, match="buyers"):
            data_service.read_catalogue(data_service.DATA_DIR, "buyers")


@pytest.mark.parametrize("qty,life", [
    (3, 2), (-1, 2), (0.00001, 1), (1, -1), (1, 8), (1, float("nan")), (0, True)
])
def test_invalid_handoff(qty, life):
    with pytest.raises(ValueError):
        analyze_surplus(dict(HANDOFF, unallocated_kg=qty, remaining_shelf_life_days=life), 2, [])


def test_no_surplus_needs_no_buyers():
    with patch.object(data_service, "read_catalogue") as read:
        result = analyze_surplus(dict(HANDOFF, unallocated_kg=0), 0, [])
        read.assert_not_called()
    assert result["status"] == "no_surplus"
    assert result["spoilage_risk"] == "none"
    assert result["recovery_percentage"] == result["surplus_percentage"] == 0
    assert result["allocations"] == []


@pytest.mark.parametrize("days,risk", [(0, "expired"), (1, "high"), (3, "medium"), (4, "low")])
def test_risk_and_expiry(profiles, days, risk):
    s = analyze_surplus(dict(HANDOFF, remaining_shelf_life_days=days), 10, profiles)
    assert s["spoilage_risk"] == risk
    if days == 0:
        assert s["status"] == "no_eligible_buyers"
        assert s["remaining_surplus_kg"] == 2
        assert all("shelf_life_exhausted" in b["reasons"] for b in s["excluded_buyers"])


def test_settings_and_exact_boundaries(buyers, profiles):
    with pytest.raises(ValueError):
        SurplusConfig(average_speed_kmph=0)
    with pytest.raises(ValueError):
        SurplusConfig(high_risk_days=3, medium_risk_days=3)
    config = SurplusConfig(high_risk_days=3, medium_risk_days=5,
                           cost_per_kg_per_km=1, average_speed_kmph=1)
    with patch.object(data_service, "read_catalogue", return_value=buyers[:2]), patch(
        "backend.services.surplus_service.calculate_haversine_distance", return_value=72.0
    ):
        result = analyze_surplus(HANDOFF, 10, profiles, config)
    assert result["spoilage_risk"] == "high"
    assert result["allocated_kg"] == 0
    assert result["assumptions"]["transport"]["average_speed_kmph_source"] == "simulation_override"
    assert set(result["excluded_buyers"][0]["reasons"]) == {"shelf_life_exhausted", "nonpositive_net_revenue"}
    assert "incompatible_crop" in result["excluded_buyers"][1]["reasons"]


def test_rounding_ties_and_charges(buyers, profiles):
    # Exercise equal terms and fractional free space on in-memory catalogue rows.
    selected = [dict(row, capacity_kg=0.33339, price_per_kg=20) for row in (buyers[0], buyers[2])]
    selected.append(dict(buyers[3], capacity_kg=0))
    config = SurplusConfig(cost_per_kg_per_km=0.05, average_speed_kmph=40)
    with patch("backend.services.surplus_service.calculate_haversine_distance", return_value=20):
        with patch.object(data_service, "read_catalogue", side_effect=[selected, selected[::-1]]):
            s = analyze_surplus(HANDOFF, 8, profiles, config)
            assert s == analyze_surplus(HANDOFF, 8, profiles, config)
    assert [b["buyer_id"] for b in s["allocations"]] == ["B001", "B003"]
    assert s["excluded_buyers"][0]["reasons"] == ["no_capacity"]
    assert s["allocated_kg"] == 0.6666 and s["remaining_surplus_kg"] == 1.3334
    assert s["total_transport_cost"] == 0.6666
    assert s["total_gross_revenue"] == 13.332
    assert s["total_net_revenue"] == 12.6654
    assert s["surplus_percentage"] == 25 and s["recovery_percentage"] == 33.33
    assert s["allocations"][0]["travel_time_hours"] == 0.5


def test_reject_break_even_and_incompatible(profiles, buyers):
    with patch.object(data_service, "read_catalogue", return_value=buyers[:2]), patch(
        "backend.services.surplus_service.calculate_haversine_distance", return_value=28.62
    ):
        result = analyze_surplus(HANDOFF, 10, profiles, SurplusConfig(cost_per_kg_per_km=1))
    assert result["status"] == "no_eligible_buyers"
    assert result["excluded_buyers"][0]["reasons"] == ["nonpositive_net_revenue"]
    assert result["total_net_revenue"] == 0


@pytest.mark.skipif(not MODEL_PATH.is_file(), reason="Requires the local Model B pipeline")
@pytest.mark.parametrize("qty,status", [(10000, "no_surplus"), (300000, "recovered"), (400000, "partial")])
def test_saved_model_and_catalogues(qty, status):
    analysis = analyze_harvest(dict(BASE, harvest_kg=qty))
    json.dumps(analysis, allow_nan=False)
    primary, s, combined = analysis["greedy"], analysis["surplus"], analysis["combined_summary"]
    assert s["status"] == status
    assert s["initial_surplus_kg"] == primary["unallocated_kg"] == analysis["unallocated_kg"]
    assert combined["confirmed_sales"] is False
    assert sum(Decimal(str(combined[k])) for k in (
        "primary_allocated_kg", "buyer_allocated_kg", "final_unallocated_kg")) == qty
    assert sum(Decimal(str(b["allocated_kg"])) for b in s["allocations"]) == Decimal(str(s["allocated_kg"]))
    for b in s["allocations"]:
        assert 0 < b["allocated_kg"] <= b["capacity_kg"]
        assert b["net_revenue"] > 0 and 0 < b["freshness_score"] <= 1
    for field in ["gross_revenue", "transport_cost", "net_revenue"]:
        assert combined["combined_" + field] == pytest.approx(primary["total_" + field] + s["total_" + field])
    if status == "recovered":
        assert s["recovery_percentage"] == 100 and combined["final_unallocated_kg"] == 0
    if status == "partial":
        assert 0 < s["recovery_percentage"] < 100
        assert len(s["allocations"]) == s["eligible_buyer_count"]
        assert all(b["allocated_kg"] == b["capacity_kg"] for b in s["allocations"])
