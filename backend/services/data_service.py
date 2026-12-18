"""Read the team's catalogue files without caching missing or invalid data."""

import json
import math
from pathlib import Path

from werkzeug.exceptions import ServiceUnavailable

from ml.preprocessing import CROPS, MARKET_DISTRICTS

SHELF_LIFE_DAYS = {"C001": 7, "C002": 30, "C003": 21}


def market_name(market_id):
    district = MARKET_DISTRICTS[market_id]
    number = (int(market_id[1:]) - 1) % 10 + 1
    return f"{district} Market {number}"


def validate_row(row, kind):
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
        if not isinstance(rows, list):
            raise ValueError
        keys = {validate_row(row, kind) for row in rows}
        if len(keys) != len(rows):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        raise ServiceUnavailable(f"The {kind} catalogue is unavailable or invalid.") from exc
    return rows
