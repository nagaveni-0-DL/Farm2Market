"""Market ranking, distance, transport cost, freshness, and revenue utilities.

Ranking Formula & Assumptions
-----------------------------
For a given crop and farmer location, each candidate market is evaluated on four
criteria:
1. Net profitability (``net_price_per_kg``):
   ``price_per_kg - (distance_km * cost_per_kg_per_km)``.
2. Estimated demand (``demand_kg``):
   Mean of supplied crop-market records. Supply one row per forecast.
3. Freshness score (``freshness_score`` in ``[0.0, 1.0]``):
   ``max(0.0, 1.0 - (travel_time_hours / (shelf_life_days * 24.0)))``,
   where ``travel_time_hours = distance_km / average_speed_kmph``.
4. Available market capacity (``capacity_kg``):
   Effective absorbable volume is ``min(demand_kg, capacity_kg)``, and capacity
   is normalized across eligible markets alongside profitability and demand.

Except for freshness, criteria are min-max normalized into ``[0.0, 1.0]``
(if all markets share the same value for a criterion, that normalized value is
``1.0`` when positive or ``0.0`` otherwise). The composite ``ranking_score`` is:

    ranking_score = (
        w_profit * norm_profitability
        + w_demand * norm_demand
        + w_freshness * freshness_score
        + w_capacity * norm_capacity
    )

Default weights are ``profitability=0.40``, ``demand=0.25``, ``freshness=0.20``,
and ``capacity=0.15`` (must sum to a positive value; weights are normalized
internally). Markets with ``capacity_kg <= 0`` or ``demand_kg <= 0`` remain in
the output if valid, or can be filtered, with ``effective_capacity_kg = 0``.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any, Mapping, Sequence

from backend.allocation.quantities import SCALE, units

EARTH_RADIUS_KM = 6371.0

DEFAULT_RANKING_WEIGHTS: dict[str, float] = {
    "profitability": 0.40,
    "demand": 0.25,
    "freshness": 0.20,
    "capacity": 0.15,
}


def _validate_number(value: Any, name: str, *, allow_zero: bool = True, allow_negative: bool = False) -> float:
    """Validate that ``value`` is a finite real number (excluding booleans)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a numeric value.")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{name} must be a finite number.")
    if not allow_negative and numeric < 0.0:
        raise ValueError(f"{name} must be non-negative.")
    if not allow_zero and numeric == 0.0:
        raise ValueError(f"{name} must be greater than zero.")
    return numeric


def _require_fields(record: Mapping[str, Any], required_fields: Sequence[str], record_name: str) -> None:
    """Ensure ``record`` is a mapping containing all ``required_fields`` with non-None values."""
    if not isinstance(record, Mapping):
        raise ValueError(f"{record_name} must be a mapping/dictionary.")
    missing = [field for field in required_fields if field not in record or record[field] is None]
    if missing:
        raise ValueError(f"{record_name} is missing required field(s): {', '.join(missing)}.")


def calculate_haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two GPS coordinates."""
    lat1_f = _validate_number(lat1, "lat1", allow_negative=True)
    lon1_f = _validate_number(lon1, "lon1", allow_negative=True)
    lat2_f = _validate_number(lat2, "lat2", allow_negative=True)
    lon2_f = _validate_number(lon2, "lon2", allow_negative=True)

    if not (-90.0 <= lat1_f <= 90.0) or not (-90.0 <= lat2_f <= 90.0):
        raise ValueError("Latitude values must be between -90 and 90 degrees.")
    if not (-180.0 <= lon1_f <= 180.0) or not (-180.0 <= lon2_f <= 180.0):
        raise ValueError("Longitude values must be between -180 and 180 degrees.")

    phi1 = math.radians(lat1_f)
    phi2 = math.radians(lat2_f)
    delta_phi = math.radians(lat2_f - lat1_f)
    delta_lambda = math.radians(lon2_f - lon1_f)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * (math.sin(delta_lambda / 2.0) ** 2)
    )
    a = min(1.0, max(0.0, a))
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(EARTH_RADIUS_KM * c, 4)


def calculate_transport_cost(distance_km: float, quantity_kg: float, cost_per_kg_per_km: float) -> float:
    """Calculate total transportation cost for moving ``quantity_kg`` over ``distance_km``."""
    dist = _validate_number(distance_km, "distance_km")
    qty = _validate_number(quantity_kg, "quantity_kg")
    rate = _validate_number(cost_per_kg_per_km, "cost_per_kg_per_km")
    return round(dist * qty * rate, 4)


def calculate_travel_time_hours(distance_km: float, average_speed_kmph: float) -> float:
    """Calculate estimated transit duration in hours."""
    dist = _validate_number(distance_km, "distance_km")
    speed = _validate_number(average_speed_kmph, "average_speed_kmph", allow_zero=False)
    return round(dist / speed, 4)


def calculate_freshness_score(travel_time_hours: float, shelf_life_days: float) -> float:
    """Return a normalized freshness score in ``[0.0, 1.0]`` after transit time."""
    travel_hours = _validate_number(travel_time_hours, "travel_time_hours")
    shelf_days = _validate_number(shelf_life_days, "shelf_life_days", allow_zero=False)

    shelf_life_hours = shelf_days * 24.0
    score = 1.0 - (travel_hours / shelf_life_hours)
    return round(max(0.0, min(1.0, score)), 4)


def calculate_revenue_metrics(
    quantity_kg: float,
    price_per_kg: float,
    distance_km: float,
    cost_per_kg_per_km: float,
) -> dict[str, float]:
    """Calculate gross revenue, transport cost, net revenue, and net price per kg."""
    qty = _validate_number(quantity_kg, "quantity_kg")
    price = _validate_number(price_per_kg, "price_per_kg")
    dist = _validate_number(distance_km, "distance_km")
    rate = _validate_number(cost_per_kg_per_km, "cost_per_kg_per_km")

    gross_revenue = round(qty * price, 4)
    transport_cost = calculate_transport_cost(dist, qty, rate)
    net_revenue = round(gross_revenue - transport_cost, 4)
    net_price_per_kg = round(price - (dist * rate), 4)

    return {
        "gross_revenue": gross_revenue,
        "transport_cost": transport_cost,
        "net_revenue": net_revenue,
        "net_price_per_kg": net_price_per_kg,
    }


def _min_max_normalize(values: Sequence[float]) -> list[float]:
    """Normalize numeric values to ``[0.0, 1.0]`` using min-max scaling."""
    if not values:
        return []
    min_val = min(values)
    max_val = max(values)
    if math.isclose(max_val, min_val):
        return [1.0 if val > 0.0 else 0.0 for val in values]
    span = max_val - min_val
    return [(val - min_val) / span for val in values]


def _coerce_numeric_string(value: Any, name: str) -> Any:
    """Convert numeric string values (e.g. from ``csv.DictReader``) to ``float``."""
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise ValueError(f"{name} must be a numeric value.")
        try:
            return float(stripped)
        except ValueError as exc:
            raise ValueError(f"{name} must be a numeric value.") from exc
    return value


def _aggregate_demand_by_market(
    demand_records: Sequence[Mapping[str, Any]],
    crop_id: str,
) -> dict[str, dict[str, float]]:
    """Aggregate demand and average price per market for a target ``crop_id``."""
    if not isinstance(demand_records, Sequence) or isinstance(demand_records, (str, bytes)):
        raise ValueError("demand_records must be a sequence of demand records.")

    grouped = {}
    for idx, record in enumerate(demand_records):
        _require_fields(record, ("market_id", "crop_id", "price_per_kg", "demand_kg"), f"demand_records[{idx}]")
        if str(record["crop_id"]) != str(crop_id):
            continue

        market_id = str(record["market_id"])
        price = _validate_number(
            _coerce_numeric_string(record["price_per_kg"], f"demand_records[{idx}].price_per_kg"),
            f"demand_records[{idx}].price_per_kg",
        )
        demand = _validate_number(
            _coerce_numeric_string(record["demand_kg"], f"demand_records[{idx}].demand_kg"),
            f"demand_records[{idx}].demand_kg",
        )

        entry = grouped.setdefault(market_id, {"price_sum": 0.0, "demand_sum": Fraction(0), "count": 0})
        entry["price_sum"] += price
        entry["demand_sum"] += Fraction(str(demand))
        entry["count"] += 1

    result: dict[str, dict[str, float]] = {}
    for market_id, entry in grouped.items():
        count = entry["count"]
        result[market_id] = {
            "price_per_kg": entry["price_sum"] / count,
            "demand_kg": int(entry["demand_sum"] * SCALE / count) / SCALE,
        }
    return result


def rank_markets(
    farmer_lat: float,
    farmer_lon: float,
    crop_id: str,
    markets: Sequence[Mapping[str, Any]],
    transport_profiles: Sequence[Mapping[str, Any]],
    demand_records: Sequence[Mapping[str, Any]],
    crop_info: Mapping[str, Any],
    weights: Mapping[str, float] | None = None,
    *,
    exclusions: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Rank candidate markets by profitability, demand, freshness, and capacity.

    Parameters
    ----------
    farmer_lat, farmer_lon:
        Origin coordinates of the farmer's harvest.
    crop_id:
        Target crop identifier matching ``crops.json`` and ``synthetic_demand.csv``.
    markets:
        List of market dicts matching ``markets.json`` contract.
    transport_profiles:
        List of transport dicts matching ``transport.json`` contract.
    demand_records:
        List of demand dicts matching ``synthetic_demand.csv`` contract.
    crop_info:
        Crop dict matching ``crops.json`` contract (requires ``crop_id``, ``shelf_life_days``).
    weights:
        Optional mapping with keys ``profitability``, ``demand``, ``freshness``, ``capacity``.
    exclusions:
        Pass a list to collect ineligible rows before normalization. Omitting
        it retains the original diagnostic ranking of all candidates.

    Returns
    -------
    list[dict[str, Any]]
        Ranked list of market evaluation dictionaries sorted descending by ``ranking_score``.
    """
    _validate_number(farmer_lat, "farmer_lat", allow_negative=True)
    _validate_number(farmer_lon, "farmer_lon", allow_negative=True)
    if not (-90.0 <= float(farmer_lat) <= 90.0) or not (-180.0 <= float(farmer_lon) <= 180.0):
        raise ValueError("Farmer coordinates must be valid latitude [-90, 90] and longitude [-180, 180].")

    if not crop_id or not isinstance(crop_id, str):
        raise ValueError("crop_id must be a non-empty string.")

    _require_fields(crop_info, ("crop_id", "shelf_life_days"), "crop_info")
    if str(crop_info["crop_id"]) != crop_id:
        raise ValueError(f"crop_info.crop_id ({crop_info['crop_id']}) does not match crop_id ({crop_id}).")
    shelf_life_days = _validate_number(crop_info["shelf_life_days"], "crop_info.shelf_life_days",
                                       allow_zero=exclusions is not None)

    if not isinstance(markets, Sequence) or isinstance(markets, (str, bytes)) or not markets:
        raise ValueError("markets must be a non-empty sequence of market records.")
    if not isinstance(transport_profiles, Sequence) or isinstance(transport_profiles, (str, bytes)):
        raise ValueError("transport_profiles must be a sequence of transport records.")

    active_weights = dict(DEFAULT_RANKING_WEIGHTS)
    if weights is not None:
        if not isinstance(weights, Mapping):
            raise ValueError("weights must be a mapping.")
        unknown_keys = [str(key) for key in weights if key not in DEFAULT_RANKING_WEIGHTS]
        if unknown_keys:
            raise ValueError(f"Unknown ranking weight key(s): {', '.join(unknown_keys)}.")
        for key, value in weights.items():
            active_weights[key] = _validate_number(value, f"weights[{key}]")

    weight_total = sum(active_weights.values())
    if weight_total <= 0.0:
        raise ValueError("Sum of ranking weights must be greater than zero.")
    norm_weights = {k: v / weight_total for k, v in active_weights.items()}

    transport_by_market: dict[str, Mapping[str, Any]] = {}
    for idx, profile in enumerate(transport_profiles):
        _require_fields(
            profile,
            ("market_id", "cost_per_kg_per_km", "average_speed_kmph"),
            f"transport_profiles[{idx}]",
        )
        profile_id = str(profile["market_id"])
        if profile_id in transport_by_market:
            raise ValueError(f"Duplicate transport profile for {profile_id}.")
        transport_by_market[profile_id] = profile

    demand_by_market = _aggregate_demand_by_market(demand_records, crop_id)

    candidates: list[dict[str, Any]] = []
    for idx, market in enumerate(markets):
        _require_fields(
            market,
            ("market_id", "market_name", "district", "latitude", "longitude", "capacity_kg"),
            f"markets[{idx}]",
        )
        market_id = str(market["market_id"])
        capacity_kg = units(market["capacity_kg"]) / SCALE

        if market_id not in transport_by_market:
            raise ValueError(f"Missing transport profile for market_id '{market_id}'.")
        if market_id not in demand_by_market:
            raise ValueError(f"Missing demand data for crop_id '{crop_id}' at market_id '{market_id}'.")

        transport = transport_by_market[market_id]
        cost_per_kg_per_km = _validate_number(
            transport["cost_per_kg_per_km"],
            f"transport[{market_id}].cost_per_kg_per_km",
        )
        average_speed_kmph = _validate_number(
            transport["average_speed_kmph"],
            f"transport[{market_id}].average_speed_kmph",
            allow_zero=False,
        )

        demand_entry = demand_by_market[market_id]
        price_per_kg = demand_entry["price_per_kg"]
        demand_kg = demand_entry["demand_kg"]

        distance_km = calculate_haversine_distance(
            farmer_lat,
            farmer_lon,
            market["latitude"],
            market["longitude"],
        )
        travel_time_hours = calculate_travel_time_hours(distance_km, average_speed_kmph)
        unit_revenue = calculate_revenue_metrics(1.0, price_per_kg, distance_km, cost_per_kg_per_km)

        if exclusions is not None:
            reasons = []
            if demand_kg == 0:
                reasons.append("no_remaining_demand")
            if capacity_kg == 0:
                reasons.append("no_remaining_capacity")
            distance = Fraction(str(distance_km))
            if distance >= Fraction(str(average_speed_kmph)) * Fraction(str(shelf_life_days)) * 24:
                reasons.append("shelf_life_exhausted")
            if Fraction(str(price_per_kg)) <= distance * Fraction(str(cost_per_kg_per_km)):
                reasons.append("nonpositive_net_price")
            if reasons:
                exclusions.append(dict(market_id=market_id, reasons=reasons, distance_km=distance_km,
                                       travel_time_hours=travel_time_hours,
                                       net_price_per_kg=unit_revenue["net_price_per_kg"]))
                continue

        freshness_score = calculate_freshness_score(travel_time_hours, shelf_life_days)
        candidates.append(
            {
                "market_id": market_id,
                "market_name": str(market["market_name"]),
                "district": str(market["district"]),
                "crop_id": crop_id,
                "distance_km": distance_km,
                "travel_time_hours": travel_time_hours,
                "cost_per_kg_per_km": cost_per_kg_per_km,
                "average_speed_kmph": average_speed_kmph,
                "price_per_kg": price_per_kg,
                "unit_transport_cost": unit_revenue["transport_cost"],
                "net_price_per_kg": unit_revenue["net_price_per_kg"],
                "demand_kg": demand_kg,
                "capacity_kg": capacity_kg,
                "effective_capacity_kg": round(min(demand_kg, capacity_kg), 4),
                "freshness_score": freshness_score,
            }
        )

    norm_profit = _min_max_normalize([max(0.0, c["net_price_per_kg"]) for c in candidates])
    norm_demand = _min_max_normalize([c["demand_kg"] for c in candidates])
    norm_capacity = _min_max_normalize([c["capacity_kg"] for c in candidates])

    for idx, candidate in enumerate(candidates):
        score = (
            norm_weights["profitability"] * norm_profit[idx]
            + norm_weights["demand"] * norm_demand[idx]
            + norm_weights["freshness"] * candidate["freshness_score"]
            + norm_weights["capacity"] * norm_capacity[idx]
        )
        candidate["ranking_score"] = round(score, 4)

    candidates.sort(
        key=lambda item: (
            item["ranking_score"],
            item["net_price_per_kg"],
            item["effective_capacity_kg"],
            item["market_id"],
        ),
        reverse=True,
    )
    return candidates
