"""Harvest allocation and strategy comparison utilities."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from backend.allocation.quantities import SCALE, fixed_targets, units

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
        "demand_kg": units(market["demand_kg"]) / SCALE,
        "capacity_kg": units(market["capacity_kg"]) / SCALE,
        "gross_revenue": metrics["gross_revenue"],
        "transport_cost": metrics["transport_cost"],
        "net_revenue": metrics["net_revenue"],
    }


def _summarize_allocation(
    strategy: str,
    harvest_units: int,
    allocations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate per-market allocations into a strategy summary dictionary."""
    total_allocated = sum(units(item["allocated_kg"], harvest=True) for item in allocations)
    if total_allocated > harvest_units:
        raise ArithmeticError("Allocation exceeds harvest.")
    total_gross = round(sum(item["gross_revenue"] for item in allocations), 4)
    total_transport = round(sum(item["transport_cost"] for item in allocations), 4)
    total_net = round(sum(item["net_revenue"] for item in allocations), 4)

    return {
        "strategy": strategy,
        "harvest_kg": harvest_units / SCALE,
        "total_allocated_kg": total_allocated / SCALE,
        "unallocated_kg": (harvest_units - total_allocated) / SCALE,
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
    total_harvest = units(harvest_kg, harvest=True)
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

        allocated = min(remaining, units(market["demand_kg"]), units(market["capacity_kg"]))
        remaining -= allocated
        allocations.append(_build_allocation_record(market, allocated / SCALE))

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
    total_harvest = units(harvest_kg, harvest=True)
    _validate_markets_for_allocation(markets)

    market_ids = [str(m["market_id"]) for m in markets]

    if fixed_shares is None:
        raw_shares = dict.fromkeys(market_ids, 1)
    else:
        if not isinstance(fixed_shares, Mapping):
            raise ValueError("fixed_shares must be a mapping of market_id to share.")
        unknown_ids = [str(mid) for mid in fixed_shares if mid not in market_ids]
        if unknown_ids:
            raise ValueError(f"fixed_shares contains unknown market_id(s): {', '.join(unknown_ids)}.")

        raw_shares: dict[str, float] = {}
        for market_id in market_ids:
            raw_val = fixed_shares.get(market_id, 0.0)
            raw_shares[market_id] = _validate_number(raw_val, f"fixed_shares[{market_id}]")

    targets = fixed_targets(total_harvest, raw_shares)
    allocations: list[dict[str, Any]] = []

    for market in markets:
        market_id = str(market["market_id"])
        allocated = min(targets[market_id], units(market["demand_kg"]), units(market["capacity_kg"]))
        allocations.append(_build_allocation_record(market, allocated / SCALE))

    return _summarize_allocation("fixed", total_harvest, allocations)


def compare_allocations(
    harvest_kg: float,
    ranked_markets: Sequence[Mapping[str, Any]],
    fixed_shares: Mapping[str, float] | None = None,
    *,
    skip_unprofitable: bool = False,
) -> dict[str, Any]:
    """Compare fixed against greedy. Keep the legacy 'optimized' response key."""
    if isinstance(ranked_markets, (list, tuple)) and not ranked_markets:
        total = units(harvest_kg, harvest=True)
        return {
            "fixed": _summarize_allocation("fixed", total, []),
            "optimized": _summarize_allocation("greedy", total, []),
            "comparison": dict.fromkeys(("allocated_kg_diff", "unallocated_surplus_diff",
                                         "gross_revenue_diff", "transport_cost_diff",
                                         "net_revenue_diff"), 0.0),
        }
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
