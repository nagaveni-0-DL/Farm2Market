"""Harvest allocation and strategy comparison utilities."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from backend.allocation.market_ranking import (
    _require_fields,
    _validate_number,
    calculate_revenue_metrics,
)

REQUIRED_ALLOCATION_MARKET_FIELDS = (
    "market_id",
    "price_per_kg",
    "distance_km",
    "cost_per_kg_per_km",
    "demand_kg",
    "capacity_kg",
)


def _validate_markets_for_allocation(markets: Sequence[Mapping[str, Any]]) -> None:
    """Validate that ``markets`` is a non-empty sequence with required allocation fields."""
    if not isinstance(markets, Sequence) or isinstance(markets, (str, bytes)) or not markets:
        raise ValueError("markets must be a non-empty sequence of market records.")

    seen_ids: set[str] = set()
    for idx, market in enumerate(markets):
        _require_fields(market, REQUIRED_ALLOCATION_MARKET_FIELDS, f"markets[{idx}]")
        market_id = str(market["market_id"])
        if market_id in seen_ids:
            raise ValueError(f"Duplicate market_id '{market_id}' in markets.")
        seen_ids.add(market_id)

        _validate_number(market["price_per_kg"], f"markets[{idx}].price_per_kg")
        _validate_number(market["distance_km"], f"markets[{idx}].distance_km")
        _validate_number(market["cost_per_kg_per_km"], f"markets[{idx}].cost_per_kg_per_km")
        _validate_number(market["demand_kg"], f"markets[{idx}].demand_kg")
        _validate_number(market["capacity_kg"], f"markets[{idx}].capacity_kg")


def _build_allocation_record(market: Mapping[str, Any], allocated_kg: float) -> dict[str, Any]:
    """Build a structured per-market allocation record with revenue metrics."""
    allocated = round(float(allocated_kg), 4)
    metrics = calculate_revenue_metrics(
        quantity_kg=allocated,
        price_per_kg=float(market["price_per_kg"]),
        distance_km=float(market["distance_km"]),
        cost_per_kg_per_km=float(market["cost_per_kg_per_km"]),
    )
    return {
        "market_id": str(market["market_id"]),
        "market_name": str(market.get("market_name", market["market_id"])),
        "allocated_kg": allocated,
        "demand_kg": round(float(market["demand_kg"]), 4),
        "capacity_kg": round(float(market["capacity_kg"]), 4),
        "gross_revenue": metrics["gross_revenue"],
        "transport_cost": metrics["transport_cost"],
        "net_revenue": metrics["net_revenue"],
    }


def _summarize_allocation(
    strategy: str,
    harvest_kg: float,
    allocations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate per-market allocations into a strategy summary dictionary."""
    total_allocated = round(sum(item["allocated_kg"] for item in allocations), 4)
    unallocated = round(max(0.0, harvest_kg - total_allocated), 4)
    total_gross = round(sum(item["gross_revenue"] for item in allocations), 4)
    total_transport = round(sum(item["transport_cost"] for item in allocations), 4)
    total_net = round(sum(item["net_revenue"] for item in allocations), 4)

    return {
        "strategy": strategy,
        "harvest_kg": round(harvest_kg, 4),
        "total_allocated_kg": total_allocated,
        "unallocated_kg": unallocated,
        "total_gross_revenue": total_gross,
        "total_transport_cost": total_transport,
        "total_net_revenue": total_net,
        "allocations": allocations,
    }


def allocate_harvest_greedy(
    harvest_kg: float,
    ranked_markets: Sequence[Mapping[str, Any]],
    *,
    skip_unprofitable: bool = False,
) -> dict[str, Any]:
    """Greedily allocate harvest across ranked markets respecting demand and capacity.

    Markets are processed in the order provided by ``ranked_markets``. For each
    market, allocation is capped at ``min(remaining_harvest, demand_kg, capacity_kg)``.
    """
    total_harvest = _validate_number(harvest_kg, "harvest_kg")
    _validate_markets_for_allocation(ranked_markets)

    remaining = total_harvest
    allocations: list[dict[str, Any]] = []

    for market in ranked_markets:
        if remaining <= 0.0:
            allocations.append(_build_allocation_record(market, 0.0))
            continue

        if skip_unprofitable:
            unit_metrics = calculate_revenue_metrics(
                1.0,
                float(market["price_per_kg"]),
                float(market["distance_km"]),
                float(market["cost_per_kg_per_km"]),
            )
            if unit_metrics["net_price_per_kg"] <= 0.0:
                allocations.append(_build_allocation_record(market, 0.0))
                continue

        max_market_intake = min(float(market["demand_kg"]), float(market["capacity_kg"]))
        allocated = min(remaining, max(0.0, max_market_intake))
        remaining = max(0.0, remaining - allocated)
        allocations.append(_build_allocation_record(market, allocated))

    return _summarize_allocation("greedy", total_harvest, allocations)


def allocate_harvest_fixed(
    harvest_kg: float,
    markets: Sequence[Mapping[str, Any]],
    fixed_shares: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Allocate harvest using fixed shares (or equal split) capped by demand and capacity.

    If ``fixed_shares`` is ``None``, harvest is split equally across all markets.
    If ``fixed_shares`` is provided, each market receives its normalized share of
    ``harvest_kg``, capped by ``min(demand_kg, capacity_kg)``. Any excess beyond a
    market's limit becomes unallocated surplus.
    """
    total_harvest = _validate_number(harvest_kg, "harvest_kg")
    _validate_markets_for_allocation(markets)

    market_ids = [str(m["market_id"]) for m in markets]

    if fixed_shares is None:
        equal_share = 1.0 / len(markets)
        normalized_shares = {market_id: equal_share for market_id in market_ids}
    else:
        if not isinstance(fixed_shares, Mapping):
            raise ValueError("fixed_shares must be a mapping of market_id to share.")
        unknown_ids = [mid for mid in fixed_shares if str(mid) not in market_ids]
        if unknown_ids:
            raise ValueError(f"fixed_shares contains unknown market_id(s): {', '.join(unknown_ids)}.")

        raw_shares: dict[str, float] = {}
        for market_id in market_ids:
            raw_val = fixed_shares.get(market_id, 0.0)
            raw_shares[market_id] = _validate_number(raw_val, f"fixed_shares[{market_id}]")

        share_sum = sum(raw_shares.values())
        if share_sum <= 0.0:
            raise ValueError("Sum of fixed_shares must be greater than zero.")
        normalized_shares = {mid: val / share_sum for mid, val in raw_shares.items()}

    remaining_harvest = total_harvest
    allocations: list[dict[str, Any]] = []

    for market in markets:
        market_id = str(market["market_id"])
        target_kg = total_harvest * normalized_shares[market_id]
        max_market_intake = min(float(market["demand_kg"]), float(market["capacity_kg"]))
        allocated = min(remaining_harvest, target_kg, max(0.0, max_market_intake))
        remaining_harvest = max(0.0, remaining_harvest - allocated)
        allocations.append(_build_allocation_record(market, allocated))

    return _summarize_allocation("fixed", total_harvest, allocations)


def compare_allocations(
    harvest_kg: float,
    ranked_markets: Sequence[Mapping[str, Any]],
    fixed_shares: Mapping[str, float] | None = None,
    *,
    skip_unprofitable: bool = False,
) -> dict[str, Any]:
    """Compare fixed allocation against optimized greedy allocation."""
    fixed_result = allocate_harvest_fixed(harvest_kg, ranked_markets, fixed_shares=fixed_shares)
    greedy_result = allocate_harvest_greedy(
        harvest_kg,
        ranked_markets,
        skip_unprofitable=skip_unprofitable,
    )

    return {
        "fixed": fixed_result,
        "optimized": greedy_result,
        "comparison": {
            "allocated_kg_diff": round(
                greedy_result["total_allocated_kg"] - fixed_result["total_allocated_kg"],
                4,
            ),
            "unallocated_surplus_diff": round(
                greedy_result["unallocated_kg"] - fixed_result["unallocated_kg"],
                4,
            ),
            "gross_revenue_diff": round(
                greedy_result["total_gross_revenue"] - fixed_result["total_gross_revenue"],
                4,
            ),
            "transport_cost_diff": round(
                greedy_result["total_transport_cost"] - fixed_result["total_transport_cost"],
                4,
            ),
            "net_revenue_diff": round(
                greedy_result["total_net_revenue"] - fixed_result["total_net_revenue"],
                4,
            ),
        },
    }
