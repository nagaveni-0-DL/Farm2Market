import math
import pytest

from backend.allocation import (
    allocate_harvest_fixed,
    allocate_harvest_greedy,
    calculate_freshness_score,
    calculate_haversine_distance,
    calculate_revenue_metrics,
    calculate_transport_cost,
    calculate_travel_time_hours,
    compare_allocations,
    rank_markets,
)


@pytest.fixture
def sample_crop():
    return {
        "crop_id": "CROP_TOMATO",
        "crop_name": "Tomato",
        "shelf_life_days": 5,
    }


@pytest.fixture
def sample_markets():
    return [
        {
            "market_id": "MKT_LOCAL",
            "market_name": "Local Mandi",
            "district": "District A",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "capacity_kg": 600.0,
        },
        {
            "market_id": "MKT_METRO",
            "market_name": "Metro Hub",
            "district": "District B",
            "latitude": 13.0827,
            "longitude": 77.5877,
            "capacity_kg": 1000.0,
        },
        {
            "market_id": "MKT_FAR",
            "market_name": "Far Market",
            "district": "District C",
            "latitude": 15.3647,
            "longitude": 75.1240,
            "capacity_kg": 800.0,
        },
    ]


@pytest.fixture
def sample_transport():
    return [
        {"market_id": "MKT_LOCAL", "cost_per_kg_per_km": 0.05, "average_speed_kmph": 40.0},
        {"market_id": "MKT_METRO", "cost_per_kg_per_km": 0.04, "average_speed_kmph": 50.0},
        {"market_id": "MKT_FAR", "cost_per_kg_per_km": 0.06, "average_speed_kmph": 45.0},
    ]


@pytest.fixture
def sample_demand():
    return [
        {
            "date": "2026-01-10",
            "crop_id": "CROP_TOMATO",
            "crop": "Tomato",
            "district": "District A",
            "market_id": "MKT_LOCAL",
            "market": "Local Mandi",
            "month": 1,
            "season": "Winter",
            "price_per_kg": 22.0,
            "arrivals_kg": 300.0,
            "demand_kg": 400.0,
        },
        {
            "date": "2026-01-10",
            "crop_id": "CROP_TOMATO",
            "crop": "Tomato",
            "district": "District B",
            "market_id": "MKT_METRO",
            "market": "Metro Hub",
            "month": 1,
            "season": "Winter",
            "price_per_kg": 28.0,
            "arrivals_kg": 500.0,
            "demand_kg": 900.0,
        },
        {
            "date": "2026-01-10",
            "crop_id": "CROP_TOMATO",
            "crop": "Tomato",
            "district": "District C",
            "market_id": "MKT_FAR",
            "market": "Far Market",
            "month": 1,
            "season": "Winter",
            "price_per_kg": 24.0,
            "arrivals_kg": 200.0,
            "demand_kg": 700.0,
        },
    ]


def test_haversine_distance_zero_and_known_pair():
    assert calculate_haversine_distance(12.9716, 77.5946, 12.9716, 77.5946) == 0.0
    dist = calculate_haversine_distance(12.9716, 77.5946, 13.0827, 77.5877)
    assert 12.0 < dist < 13.0


def test_transport_cost_and_revenue_metrics():
    cost = calculate_transport_cost(distance_km=50.0, quantity_kg=200.0, cost_per_kg_per_km=0.05)
    assert cost == 500.0

    metrics = calculate_revenue_metrics(
        quantity_kg=200.0,
        price_per_kg=25.0,
        distance_km=50.0,
        cost_per_kg_per_km=0.05,
    )
    assert metrics["gross_revenue"] == 5000.0
    assert metrics["transport_cost"] == 500.0
    assert metrics["net_revenue"] == 4500.0
    assert metrics["net_price_per_kg"] == 22.5


def test_freshness_score_normalized_bounds():
    assert calculate_freshness_score(0.0, shelf_life_days=5) == 1.0
    assert calculate_freshness_score(60.0, shelf_life_days=5) == 0.5
    assert calculate_freshness_score(200.0, shelf_life_days=5) == 0.0
    travel = calculate_travel_time_hours(distance_km=100.0, average_speed_kmph=50.0)
    assert travel == 2.0
    assert 0.0 <= calculate_freshness_score(travel, shelf_life_days=5) <= 1.0


def test_market_ranking_orders_best_market_first(
    sample_crop, sample_markets, sample_transport, sample_demand
):
    ranked = rank_markets(
        farmer_lat=12.9716,
        farmer_lon=77.5946,
        crop_id="CROP_TOMATO",
        markets=sample_markets,
        transport_profiles=sample_transport,
        demand_records=sample_demand,
        crop_info=sample_crop,
    )
    assert len(ranked) == 3
    assert ranked[0]["market_id"] == "MKT_METRO"
    assert ranked[-1]["market_id"] == "MKT_FAR"
    scores = [m["ranking_score"] for m in ranked]
    assert scores == sorted(scores, reverse=True)
    for market in ranked:
        assert 0.0 <= market["freshness_score"] <= 1.0
        assert 0.0 <= market["ranking_score"] <= 1.0


def test_greedy_allocation_respects_demand_capacity_and_harvest(
    sample_crop, sample_markets, sample_transport, sample_demand
):
    ranked = rank_markets(
        farmer_lat=12.9716,
        farmer_lon=77.5946,
        crop_id="CROP_TOMATO",
        markets=sample_markets,
        transport_profiles=sample_transport,
        demand_records=sample_demand,
        crop_info=sample_crop,
    )
    # Metro effective cap = min(900, 1000) = 900
    # Local effective cap = min(400, 600) = 400
    # Far effective cap = min(700, 800) = 700
    result = allocate_harvest_greedy(harvest_kg=1100.0, ranked_markets=ranked)

    assert result["total_allocated_kg"] == 1100.0
    assert result["unallocated_kg"] == 0.0

    by_id = {item["market_id"]: item for item in result["allocations"]}
    assert by_id["MKT_METRO"]["allocated_kg"] == 900.0
    assert by_id["MKT_LOCAL"]["allocated_kg"] == 200.0
    assert by_id["MKT_FAR"]["allocated_kg"] == 0.0

    for item in result["allocations"]:
        assert item["allocated_kg"] <= item["demand_kg"]
        assert item["allocated_kg"] <= item["capacity_kg"]


def test_unallocated_surplus_when_harvest_exceeds_total_intake(
    sample_crop, sample_markets, sample_transport, sample_demand
):
    ranked = rank_markets(
        farmer_lat=12.9716,
        farmer_lon=77.5946,
        crop_id="CROP_TOMATO",
        markets=sample_markets,
        transport_profiles=sample_transport,
        demand_records=sample_demand,
        crop_info=sample_crop,
    )
    # Total effective intake = 900 + 400 + 700 = 2000 kg
    result = allocate_harvest_greedy(harvest_kg=2500.0, ranked_markets=ranked)
    assert result["total_allocated_kg"] == 2000.0
    assert result["unallocated_kg"] == 500.0


def test_zero_harvest_allocation(sample_crop, sample_markets, sample_transport, sample_demand):
    ranked = rank_markets(
        farmer_lat=12.9716,
        farmer_lon=77.5946,
        crop_id="CROP_TOMATO",
        markets=sample_markets,
        transport_profiles=sample_transport,
        demand_records=sample_demand,
        crop_info=sample_crop,
    )
    greedy = allocate_harvest_greedy(harvest_kg=0.0, ranked_markets=ranked)
    fixed = allocate_harvest_fixed(harvest_kg=0.0, markets=ranked)

    assert greedy["total_allocated_kg"] == 0.0
    assert greedy["unallocated_kg"] == 0.0
    assert greedy["total_net_revenue"] == 0.0
    assert fixed["total_allocated_kg"] == 0.0
    assert fixed["unallocated_kg"] == 0.0
    assert fixed["total_net_revenue"] == 0.0


def test_fixed_vs_optimized_comparison(
    sample_crop, sample_markets, sample_transport, sample_demand
):
    ranked = rank_markets(
        farmer_lat=12.9716,
        farmer_lon=77.5946,
        crop_id="CROP_TOMATO",
        markets=sample_markets,
        transport_profiles=sample_transport,
        demand_records=sample_demand,
        crop_info=sample_crop,
    )
    # With 1500 kg:
    # Equal fixed split = 500 kg each -> MKT_LOCAL capped at 400 kg (100 kg becomes unallocated).
    # Greedy allocates 900 to MKT_METRO, 400 to MKT_LOCAL, 200 to MKT_FAR (0 unallocated).
    comparison = compare_allocations(harvest_kg=1500.0, ranked_markets=ranked)

    assert comparison["fixed"]["total_allocated_kg"] == 1400.0
    assert comparison["fixed"]["unallocated_kg"] == 100.0
    assert comparison["optimized"]["total_allocated_kg"] == 1500.0
    assert comparison["optimized"]["unallocated_kg"] == 0.0
    assert comparison["comparison"]["net_revenue_diff"] > 0.0
    assert comparison["comparison"]["unallocated_surplus_diff"] == -100.0


def test_invalid_inputs_and_missing_data(
    sample_crop, sample_markets, sample_transport, sample_demand
):
    with pytest.raises(ValueError):
        calculate_haversine_distance(95.0, 77.0, 12.0, 77.0)

    with pytest.raises(ValueError):
        calculate_transport_cost(-10.0, 100.0, 0.05)

    with pytest.raises(ValueError):
        calculate_freshness_score(10.0, shelf_life_days=0)

    with pytest.raises(ValueError):
        calculate_revenue_metrics(100.0, 20.0, 10.0, float("nan"))

    # Missing transport profile
    with pytest.raises(ValueError, match="Missing transport profile"):
        rank_markets(
            farmer_lat=12.9716,
            farmer_lon=77.5946,
            crop_id="CROP_TOMATO",
            markets=sample_markets,
            transport_profiles=sample_transport[:-1],
            demand_records=sample_demand,
            crop_info=sample_crop,
        )

    # Missing required field in market
    bad_market = dict(sample_markets[0])
    del bad_market["capacity_kg"]
    with pytest.raises(ValueError, match="missing required field"):
        rank_markets(
            farmer_lat=12.9716,
            farmer_lon=77.5946,
            crop_id="CROP_TOMATO",
            markets=[bad_market],
            transport_profiles=sample_transport,
            demand_records=sample_demand,
            crop_info=sample_crop,
        )

    # Invalid negative harvest and unknown fixed_shares
    ranked = rank_markets(
        farmer_lat=12.9716,
        farmer_lon=77.5946,
        crop_id="CROP_TOMATO",
        markets=sample_markets,
        transport_profiles=sample_transport,
        demand_records=sample_demand,
        crop_info=sample_crop,
    )
    with pytest.raises(ValueError):
        allocate_harvest_greedy(harvest_kg=-50.0, ranked_markets=ranked)

    with pytest.raises(ValueError, match="unknown market_id"):
        allocate_harvest_fixed(harvest_kg=100.0, markets=ranked, fixed_shares={"UNKNOWN": 1.0})


def test_zero_demand_and_zero_capacity_edge_cases(
    sample_crop, sample_markets, sample_transport, sample_demand
):
    zero_demand = [dict(row) for row in sample_demand]
    zero_demand[0]["demand_kg"] = 0.0  # MKT_LOCAL has 0 demand

    zero_capacity_markets = [dict(m) for m in sample_markets]
    zero_capacity_markets[2]["capacity_kg"] = 0.0  # MKT_FAR has 0 capacity

    ranked = rank_markets(
        farmer_lat=12.9716,
        farmer_lon=77.5946,
        crop_id="CROP_TOMATO",
        markets=zero_capacity_markets,
        transport_profiles=sample_transport,
        demand_records=zero_demand,
        crop_info=sample_crop,
    )

    greedy = allocate_harvest_greedy(harvest_kg=1200.0, ranked_markets=ranked)
    fixed = allocate_harvest_fixed(harvest_kg=1200.0, markets=ranked)

    greedy_by_id = {a["market_id"]: a for a in greedy["allocations"]}
    fixed_by_id = {a["market_id"]: a for a in fixed["allocations"]}

    assert greedy_by_id["MKT_LOCAL"]["allocated_kg"] == 0.0
    assert greedy_by_id["MKT_FAR"]["allocated_kg"] == 0.0
    assert greedy_by_id["MKT_METRO"]["allocated_kg"] == 900.0
    assert greedy["total_allocated_kg"] == 900.0
    assert greedy["unallocated_kg"] == 300.0

    assert fixed_by_id["MKT_LOCAL"]["allocated_kg"] == 0.0
    assert fixed_by_id["MKT_FAR"]["allocated_kg"] == 0.0
    assert fixed_by_id["MKT_METRO"]["allocated_kg"] == 400.0
    assert fixed["total_allocated_kg"] == 400.0
    assert fixed["unallocated_kg"] == 800.0


def test_invalid_ranking_weight_keys(
    sample_crop, sample_markets, sample_transport, sample_demand
):
    with pytest.raises(ValueError, match="Unknown ranking weight key"):
        rank_markets(
            farmer_lat=12.9716,
            farmer_lon=77.5946,
            crop_id="CROP_TOMATO",
            markets=sample_markets,
            transport_profiles=sample_transport,
            demand_records=sample_demand,
            crop_info=sample_crop,
            weights={"profit": 0.5, "demand": 0.5},
        )


def test_rank_markets_accepts_csv_numeric_strings(
    sample_crop, sample_markets, sample_transport, sample_demand
):
    csv_like_demand = [
        {
            **row,
            "price_per_kg": str(row["price_per_kg"]),
            "demand_kg": str(row["demand_kg"]),
        }
        for row in sample_demand
    ]

    ranked_numeric = rank_markets(
        farmer_lat=12.9716,
        farmer_lon=77.5946,
        crop_id="CROP_TOMATO",
        markets=sample_markets,
        transport_profiles=sample_transport,
        demand_records=sample_demand,
        crop_info=sample_crop,
    )
    ranked_csv = rank_markets(
        farmer_lat=12.9716,
        farmer_lon=77.5946,
        crop_id="CROP_TOMATO",
        markets=sample_markets,
        transport_profiles=sample_transport,
        demand_records=csv_like_demand,
        crop_info=sample_crop,
    )

    assert ranked_csv == ranked_numeric


@pytest.mark.parametrize(
    "field,bad_value,error_match",
    [
        ("price_per_kg", "not_a_number", "must be a numeric value"),
        ("demand_kg", "abc", "must be a numeric value"),
        ("price_per_kg", "", "must be a numeric value"),
        ("demand_kg", "   ", "must be a numeric value"),
        ("price_per_kg", "nan", "must be a finite number"),
        ("demand_kg", "inf", "must be a finite number"),
        ("price_per_kg", "-5.0", "must be non-negative"),
        ("demand_kg", "-10", "must be non-negative"),
    ],
)
def test_rank_markets_rejects_invalid_or_empty_demand_strings(
    sample_crop, sample_markets, sample_transport, sample_demand, field, bad_value, error_match
):
    bad_demand = [dict(row) for row in sample_demand]
    bad_demand[0][field] = bad_value

    with pytest.raises(ValueError, match=error_match):
        rank_markets(
            farmer_lat=12.9716,
            farmer_lon=77.5946,
            crop_id="CROP_TOMATO",
            markets=sample_markets,
            transport_profiles=sample_transport,
            demand_records=bad_demand,
            crop_info=sample_crop,
        )
