"""Read the team's catalogue files without caching missing or invalid data."""

import json
import math
import re
from pathlib import Path

from werkzeug.exceptions import ServiceUnavailable

from ml.preprocessing import CROPS, DISTRICTS, MARKET_DISTRICTS

SHELF_LIFE_DAYS = {"C001": 7, "C002": 30, "C003": 21}
DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def market_name(market_id):
    district = MARKET_DISTRICTS[market_id]
    number = (int(market_id[1:]) - 1) % 10 + 1
    return f"{district} Market {number}"


def validate_row(row, kind):
    if kind == "buyers":
        key = row["buyer_id"]
        if not re.fullmatch(r"B[0-9]{3}", key) or key == "B000":
            raise ValueError("Invalid buyer ID")
        if not isinstance(row["buyer_name"], str) or not row["buyer_name"].strip():
            raise ValueError("Invalid buyer name")
        if row["buyer_type"] not in ("Restaurant", "Wholesaler", "Processing Unit"):
            raise ValueError("Invalid buyer type")
        if row["district"] not in DISTRICTS:
            raise ValueError("Invalid district")
        accepted = row["accepted_crop_ids"]
        if (not isinstance(accepted, list) or not accepted or len(set(accepted)) != len(accepted)
                or not set(accepted) <= CROPS.keys()):
            raise ValueError("Invalid accepted crops")
        for field, low, high in (("latitude", -90, 90), ("longitude", -180, 180),
                                 ("price_per_kg", 0, math.inf), ("capacity_kg", 0, math.inf)):
            value = row[field]
            if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f"Invalid {field}")
        return key
    if kind == "crops":
        key = row["crop_id"]
        days = row["shelf_life_days"]
        if row["crop_name"] != CROPS[key] or type(days) is not int or days != SHELF_LIFE_DAYS[key]:
            raise ValueError
    else:
        key = row["market_id"]
        if row["district"] != MARKET_DISTRICTS[key] or row["market_name"] != market_name(key):
            raise ValueError
        for field, low, high in [
            ("latitude", -90, 90), ("longitude", -180, 180), ("capacity_kg", 0, math.inf)
        ]:
            value = row[field]
            if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError
    return key


def read_catalogue(directory, kind):
    path = Path(directory) / f"{kind}.json"
    try:
        rows = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(rows, list) or (kind == "buyers" and not rows):
            raise ValueError
        keys = {validate_row(row, kind) for row in rows}
        if len(keys) != len(rows):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        raise ServiceUnavailable(f"The {kind} catalogue is unavailable or invalid.") from exc
    return rows


def load_transport(market_ids, required_ids, *, data_dir=None):
    """Check references against the full catalogue, coverage against the selection."""
    try:
        rows = json.loads(((data_dir or DATA_DIR) / "transport.json").read_text(encoding="utf-8-sig"))
        if not isinstance(rows, list):
            raise ValueError
        seen = set()
        for row in rows:
            key = row["market_id"]
            if key not in market_ids or key in seen:
                raise ValueError
            seen.add(key)
            for field in ("cost_per_kg_per_km", "average_speed_kmph"):
                value = row[field]
                if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
                    raise ValueError
            if row["average_speed_kmph"] == 0:
                raise ValueError
        if not set(required_ids).issubset(seen):
            raise ValueError
        return rows
    except (OSError, KeyError, ValueError, TypeError, OverflowError) as exc:
        raise ServiceUnavailable("Transport profiles are missing or invalid.") from exc
