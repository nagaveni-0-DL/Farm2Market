"""Backend-only harvest and surplus recommendations. No inventory reservations."""

from datetime import date
from pathlib import Path

from werkzeug.exceptions import ServiceUnavailable

from backend.allocation import compare_allocations, rank_markets
from backend.allocation.market_ranking import _validate_number
from backend.allocation.quantities import remaining_kg, units
from backend.services import data_service
from backend.services.market_estimates import FIELDS, historical_inputs
from backend.services.surplus_service import SurplusConfig, analyze_surplus, combined_summary
from ml import predict
from ml.preprocessing import DISTRICTS, SEASON_BY_MONTH
from ml.train_model import MODEL_PATH

COMMITMENTS = ("demand_already_met_kg", "existing_capacity_usage_kg")


class InvalidHarvest(ValueError):
    """Only request validation messages are safe to show to clients."""


def _validate_request(request, crops, markets):
    if not isinstance(request, dict):
        raise ValueError("Expected a harvest object.")
    required = {"crop_id", "harvest_date", "harvest_kg", "farm", "remaining_shelf_life_days"}
    if not required <= request.keys() or request.keys() - required - {"market_ids", "market_inputs"}:
        raise ValueError("Missing or unknown harvest fields.")
    crop_id = request["crop_id"]
    if not isinstance(crop_id, str) or crop_id not in crops:
        raise ValueError("Unknown crop_id.")
    units(request["harvest_kg"], harvest=True)
    try:
        day = date.fromisoformat(request["harvest_date"])
        if day.isoformat() != request["harvest_date"]:
            raise ValueError
    except (ValueError, TypeError) as exc:
        raise ValueError("Expected harvest_date in YYYY-MM-DD format.") from exc
    life = _validate_number(request["remaining_shelf_life_days"], "remaining_shelf_life_days")
    if life > crops[crop_id]["shelf_life_days"]:
        raise ValueError("Remaining life exceeds the crop shelf life.")
    farm = request["farm"]
    if not isinstance(farm, dict) or farm.get("district") not in DISTRICTS:
        raise ValueError("Invalid farm district.")
    for key, bound in [("latitude", 90), ("longitude", 180)]:
        if abs(_validate_number(farm.get(key), key, allow_negative=True)) > bound:
            raise ValueError(f"Invalid farm {key}.")
    ids = request.get("market_ids", list(markets))
    if (not isinstance(ids, list) or not ids or
            not all(isinstance(k, str) and k in markets for k in ids) or len(ids) != len(set(ids))):
        raise ValueError("market_ids must be a nonempty list of distinct catalogue IDs.")
    overrides = request.get("market_inputs", {})
    if not isinstance(overrides, dict) or not overrides.keys() <= set(ids):
        raise ValueError("market_inputs must be keyed by selected market IDs.")
    for values in overrides.values():
        if not isinstance(values, dict) or values.keys() - set(FIELDS + COMMITMENTS):
            raise ValueError("Invalid market input fields.")
        for key, value in values.items():
            _validate_number(value, key)
    return day, [markets[k] for k in ids], overrides


def _market_inputs(crop_id, day, selected, overrides, data_dir):
    estimates = historical_inputs(crop_id, day, selected, data_dir=data_dir)
    inputs = {}
    for market in selected:
        key = market["market_id"]
        supplied = overrides.get(key, {})
        info = estimates[key]
        sources = {}
        for field in FIELDS:
            sources[field] = "user" if field in supplied else info["source"]
        for field in COMMITMENTS:
            sources[field] = "user" if field in supplied else "assumed_zero"
            info[field] = 0
        info.update(supplied)
        if all(field in supplied for field in FIELDS):
            info.update(source="user", sample_count=0, fallback_level=None, scope=None)
        info.update(market_id=key, market_name=market["market_name"], district=market["district"],
                    sources=sources, daily_capacity_kg=market["capacity_kg"],
                    predicted_demand_kg=None, remaining_demand_kg=None,
                    remaining_capacity_kg=remaining_kg(market["capacity_kg"],
                                                       info["existing_capacity_usage_kg"]))
        inputs[key] = info
    return inputs


def _forecast(day, crop, inputs, model_path):
    records = []
    excluded = []
    for key, info in inputs.items():
        missing = [field for field in FIELDS if info[field] is None]
        if missing:
            excluded.append(dict(market_id=key, reasons=["estimate_unavailable"], missing=missing))
            continue
        records.append(dict(date=day.isoformat(), month=day.month, season=SEASON_BY_MONTH[day.month],
                            crop_id=crop["crop_id"], crop=crop["crop_name"], market_id=key,
                            market=info["market_name"], district=info["district"],
                            price_per_kg=info["price_per_kg"], arrivals_kg=info["arrivals_kg"]))
    try:
        if not records:
            # Do not misrepresent a missing model as a valid empty analysis.
            predict.load_model(model_path)
            return [], excluded
        predictions = predict.predict_batch(records, model_path)
    except FileNotFoundError as exc:
        raise ServiceUnavailable("Demand model is missing.") from exc
    except predict.ModelLoadError as exc:
        raise ServiceUnavailable("Demand model cannot be loaded or used.") from exc

    for record, kg in zip(records, predictions, strict=True):
        info = inputs[record["market_id"]]
        info["predicted_demand_kg"] = kg
        info["remaining_demand_kg"] = remaining_kg(kg, info["demand_already_met_kg"])
        record["demand_kg"] = info["remaining_demand_kg"]
    return records, excluded


def analyze_harvest(request, *, surplus_config=SurplusConfig(), data_dir=None, model_path=None):
    """Return both primary strategies and buyer recommendations for the greedy balance."""
    directory = Path(data_dir or data_service.DATA_DIR)
    crops = {row["crop_id"]: row for row in data_service.read_catalogue(directory, "crops")}
    markets = {row["market_id"]: row for row in data_service.read_catalogue(directory, "markets")}
    if not crops or not markets:
        raise ServiceUnavailable("Crop or market catalogue is empty.")
    try:
        day, selected, overrides = _validate_request(request, crops, markets)
    except ValueError as exc:
        raise InvalidHarvest(str(exc)) from exc
    except OverflowError as exc:
        raise InvalidHarvest("Numeric input is out of range.") from exc
    crop = crops[request["crop_id"]]
    farm = request["farm"]
    life = request["remaining_shelf_life_days"]
    profiles = data_service.load_transport(markets, [m["market_id"] for m in selected], data_dir=directory)
    inputs = _market_inputs(crop["crop_id"], day, selected, overrides, directory)
    records, excluded = _forecast(day, crop, inputs, model_path or MODEL_PATH)
    candidates = [dict(markets[r["market_id"]], capacity_kg=inputs[r["market_id"]]["remaining_capacity_kg"])
                  for r in records]
    ranked = []
    if candidates:
        ranked = rank_markets(farm["latitude"], farm["longitude"], crop["crop_id"], candidates,
                              profiles, records, dict(crop, shelf_life_days=life), exclusions=excluded)
    comparison = compare_allocations(request["harvest_kg"], ranked)
    greedy = comparison["optimized"]
    balance = greedy["unallocated_kg"]
    status = "partial" if balance else "complete"
    if not ranked:
        status = "no_eligible_markets" if records else "estimates_unavailable"
    warnings = [
        "Synthetic demand estimates are not verified available demand.",
        "Automatic inputs are historical synthetic medians, not live prices or arrivals.",
        "Haversine distance ignores roads and delays. Net revenue deducts transport only.",
        "Weighted ranking and greedy allocation do not guarantee maximum revenue.",
    ]
    if any("assumed_zero" in row["sources"].values() for row in inputs.values()):
        warnings.append("Missing commitments are assumed zero. Arrivals are not deducted.")
    if len(records) < len(selected):
        warnings.append("Some markets lack earlier observations or complete overrides.")
    harvest = dict(crop_id=crop["crop_id"], crop_name=crop["crop_name"], harvest_date=day.isoformat(),
                   farm={k: farm[k] for k in ("latitude", "longitude", "district")},
                   remaining_shelf_life_days=life)
    handoff = dict(harvest, unallocated_kg=balance)
    surplus = analyze_surplus(handoff, request["harvest_kg"], profiles, surplus_config, data_dir=directory)
    return {
        "status": status, "synthetic_data": True, "warnings": warnings,
        "harvest": dict(harvest, harvest_kg=request["harvest_kg"]),
        "market_inputs": inputs, "ranked_markets": ranked, "excluded_markets": excluded,
        "greedy": greedy, "fixed": comparison["fixed"], "comparison": comparison["comparison"],
        "unallocated_kg": balance, "surplus_input": handoff,
        "surplus": surplus, "combined_summary": combined_summary(greedy, surplus),
    }
