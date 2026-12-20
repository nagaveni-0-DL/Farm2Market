"""Synthetic historical medians for a single analysis date and crop."""

import csv
from collections import defaultdict
from datetime import date
from math import isfinite
from statistics import median

from werkzeug.exceptions import ServiceUnavailable

from backend.services import data_service
from ml.preprocessing import CROPS, MARKET_DISTRICTS, SEASON_BY_MONTH

LEVELS = ("crop_market_season", "crop_market", "crop_district_season",
          "crop_district", "crop")
FIELDS = ("price_per_kg", "arrivals_kg")


def historical_inputs(crop_id, analysis_date: date, markets, *, data_dir=None):
    """Read the CSV once. No target column is required or used."""
    season = SEASON_BY_MONTH[analysis_date.month]
    groups = defaultdict(list)
    try:
        with ((data_dir or data_service.DATA_DIR) / "synthetic_demand.csv").open(
            encoding="utf-8-sig", newline=""
        ) as stream:
            reader = csv.DictReader(stream)
            required = {"date", "crop_id", "market_id", "district", "season", *FIELDS}
            headers = reader.fieldnames or []
            if not required.issubset(headers) or len(set(headers)) != len(headers):
                raise ValueError
            has_rows = False
            for row in reader:
                has_rows = True
                if row["crop_id"] not in CROPS:
                    raise ValueError
                if row["crop_id"] != crop_id:
                    continue
                day = date.fromisoformat(row["date"])
                if day >= analysis_date:
                    continue
                key, district = row["market_id"], row["district"]
                if MARKET_DISTRICTS[key] != district or row["season"] != SEASON_BY_MONTH[day.month]:
                    raise ValueError
                values = tuple(float(row[field]) for field in FIELDS)
                if not all(isfinite(x) and x >= 0 for x in values):
                    raise ValueError
                for group in ((key, row["season"]), (key,), (district, row["season"]), (district,), ()):
                    groups[group].append(values)
            if not has_rows:
                raise ValueError
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        raise ServiceUnavailable("Demand history is missing or invalid.") from exc

    results = {}
    for market in markets:
        key, district = market["market_id"], market["district"]
        choices = [(key, season), (key,), (district, season), (district,), ()]
        for level, group in enumerate(choices, 1):
            samples = groups.get(group)
            if samples:
                prices, arrivals = zip(*samples)
                results[key] = dict(price_per_kg=median(prices), arrivals_kg=median(arrivals),
                                    source="historical_synthetic", scope=LEVELS[level - 1],
                                    sample_count=len(samples), fallback_level=level)
                break
        else:
            results[key] = dict(price_per_kg=None, arrivals_kg=None, source="unavailable",
                                scope=None, sample_count=0, fallback_level=None)
    return results
