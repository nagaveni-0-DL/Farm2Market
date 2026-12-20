"""Simulated alternative-buyer recommendations for the primary greedy balance."""

from dataclasses import dataclass
from decimal import Decimal
from statistics import median

from backend.allocation import (
    calculate_freshness_score, calculate_haversine_distance,
    calculate_revenue_metrics, calculate_travel_time_hours,
)
from backend.allocation.market_ranking import _validate_number
from backend.allocation.quantities import SCALE, units
from backend.services import data_service
from ml.preprocessing import CROPS


@dataclass(frozen=True)
class SurplusConfig:
    high_risk_days: float = 1
    medium_risk_days: float = 3
    cost_per_kg_per_km: float | None = None
    average_speed_kmph: float | None = None

    def __post_init__(self):
        _validate_number(self.high_risk_days, "high_risk_days")
        _validate_number(self.medium_risk_days, "medium_risk_days")
        if self.high_risk_days >= self.medium_risk_days:
            raise ValueError("High risk must have the shorter shelf-life threshold.")
        if self.cost_per_kg_per_km is not None:
            _validate_number(self.cost_per_kg_per_km, "cost_per_kg_per_km")
        if self.average_speed_kmph is not None:
            _validate_number(self.average_speed_kmph, "average_speed_kmph", allow_zero=False)


def _risk(days, config):
    if days == 0:
        return "expired"
    if days <= config.high_risk_days:
        return "high"
    if days <= config.medium_risk_days:
        return "medium"
    return "low"


def _transport(profiles, config):
    settings = {}
    for key in ("cost_per_kg_per_km", "average_speed_kmph"):
        override = getattr(config, key)
        settings[key] = median(p[key] for p in profiles) if override is None else override
        settings[key + "_source"] = "market_profile_median" if override is None else "simulation_override"
    return settings


def _rank(buyers, handoff, transport):
    farm = handoff["farm"]
    life = handoff["remaining_shelf_life_days"]
    speed = transport["average_speed_kmph"]
    rate = transport["cost_per_kg_per_km"]
    eligible, excluded = [], []
    for buyer in buyers:
        identity = {key: buyer[key] for key in ("buyer_id", "buyer_name", "buyer_type", "district")}
        distance = calculate_haversine_distance(
            farm["latitude"], farm["longitude"], buyer["latitude"], buyer["longitude"])
        hours = calculate_travel_time_hours(distance, speed)
        price = buyer["price_per_kg"]
        capacity = units(buyer["capacity_kg"]) / SCALE
        margin = Decimal(str(price)) - Decimal(str(distance)) * Decimal(str(rate))
        reasons = []
        if handoff["crop_id"] not in buyer["accepted_crop_ids"]:
            reasons.append("incompatible_crop")
        if capacity == 0:
            reasons.append("no_capacity")
        if Decimal(str(distance)) >= Decimal(str(speed)) * Decimal(str(life)) * 24:
            reasons.append("shelf_life_exhausted")
        if margin <= 0:
            reasons.append("nonpositive_net_revenue")
        if reasons:
            excluded.append(dict(identity, reasons=reasons))
            continue
        eligible.append(dict(identity, capacity_kg=capacity, price_per_kg=price,
                             distance_km=distance, travel_time_hours=hours,
                             freshness_score=calculate_freshness_score(hours, life),
                             net_price_per_kg=float(margin)))
    eligible.sort(key=lambda b: (-b["net_price_per_kg"], -b["freshness_score"],
                                 b["distance_km"], b["buyer_id"]))
    return eligible, excluded


def analyze_surplus(handoff, harvest_kg, profiles, config=SurplusConfig(), *, data_dir=None):
    """Use only unallocated_kg from the original handoff. Never book a sale."""
    total = units(harvest_kg, harvest=True)
    initial = units(handoff["unallocated_kg"], harvest=True)
    if initial > total:
        raise ValueError("Surplus exceeds harvest.")
    crop_id = handoff["crop_id"]
    if crop_id not in CROPS or handoff["crop_name"] != CROPS[crop_id]:
        raise ValueError("Invalid surplus crop.")
    life = _validate_number(handoff["remaining_shelf_life_days"], "remaining_shelf_life_days")
    if life > data_service.SHELF_LIFE_DAYS[crop_id]:
        raise ValueError("Remaining life exceeds the crop shelf life.")
    result = {
        "status": "no_surplus", "initial_surplus_kg": initial / SCALE,
        "surplus_percentage": round(100 * initial / total, 4) if total else 0,
        "remaining_shelf_life_days": life,
        "spoilage_risk": _risk(life, config) if initial else "none",
        "allocated_kg": 0, "remaining_surplus_kg": 0, "recovery_percentage": 0,
        "total_gross_revenue": 0, "total_transport_cost": 0, "total_net_revenue": 0,
        "allocations": [], "ranked_buyers": [], "excluded_buyers": [], "eligible_buyer_count": 0,
        "assumptions": {
            "high_risk_days": config.high_risk_days, "medium_risk_days": config.medium_risk_days,
            "transport": None, "confirmed_sales": False,
            "limitations": [
                "Simulation only. Buyer prices and full daily capacities are unconfirmed.",
                "Transport assumptions are not buyer-specific. Distances ignore roads and delays.",
                "Spoilage risk is a shelf-life heuristic. Net revenue deducts freight only.",
            ],
        },
    }
    if not initial:
        return result

    buyers = data_service.read_catalogue(data_dir or data_service.DATA_DIR, "buyers")
    transport = _transport(profiles, config)
    result["assumptions"]["transport"] = transport
    ranked, excluded = _rank(buyers, handoff, transport)
    remaining = initial
    for buyer in ranked:
        if remaining == 0:
            break
        amount = min(remaining, units(buyer["capacity_kg"]))
        metrics = calculate_revenue_metrics(amount / SCALE, buyer["price_per_kg"],
                                            buyer["distance_km"], transport["cost_per_kg_per_km"])
        if metrics["net_revenue"] <= 0:
            # A tiny shipment can round to zero INR despite a positive unit margin.
            excluded.append(dict(buyer, reasons=["nonpositive_net_revenue"]))
            continue
        result["allocations"].append(dict(buyer, allocated_kg=amount / SCALE, **metrics))
        remaining -= amount
    recovered = initial - remaining
    excluded_ids = {row["buyer_id"] for row in excluded}
    result["ranked_buyers"] = [b for b in ranked if b["buyer_id"] not in excluded_ids]
    result.update(
        status="recovered" if not remaining else "partial" if recovered else "no_eligible_buyers",
        allocated_kg=recovered / SCALE, remaining_surplus_kg=remaining / SCALE,
        recovery_percentage=round(100 * recovered / initial, 4),
        eligible_buyer_count=len(buyers) - len(excluded),
        excluded_buyers=sorted(excluded, key=lambda row: row["buyer_id"]),
    )
    for field in ("gross_revenue", "transport_cost", "net_revenue"):
        result["total_" + field] = float(sum(Decimal(str(row[field])) for row in result["allocations"]))
    return result


def combined_summary(primary, surplus):
    """Combine greedy and alternative shipments only. Fixed is a separate comparison."""
    total = units(primary["harvest_kg"], harvest=True)
    first = units(primary["total_allocated_kg"], harvest=True)
    second = units(surplus["allocated_kg"], harvest=True)
    final = units(surplus["remaining_surplus_kg"], harvest=True)
    if total != first + second + final or total - first != units(surplus["initial_surplus_kg"], harvest=True):
        raise ArithmeticError("Combined harvest quantities do not balance.")
    summary = dict(harvest_kg=total / SCALE, primary_allocated_kg=first / SCALE,
                   initial_surplus_kg=(total - first) / SCALE, buyer_allocated_kg=second / SCALE,
                   final_unallocated_kg=final / SCALE, confirmed_sales=False)
    for field in ("gross_revenue", "transport_cost", "net_revenue"):
        key = "total_" + field
        summary["combined_" + field] = float(Decimal(str(primary[key])) + Decimal(str(surplus[key])))
    return summary
