"""Shared schema checks and feature engineering for training and inference."""

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder

TARGET = "demand_kg"
IDS = ["crop_id", "market_id"]
LABELS = ["crop", "district", "market", "season"]
QUANTITIES = ["price_per_kg", "arrivals_kg"]
INPUTS = ["date", *IDS, *LABELS, "month", *QUANTITIES]
DEMAND_INPUTS = [name for name in INPUTS if name != "price_per_kg"]
CROPS = {"C001": "Tomato", "C002": "Onion", "C003": "Potato"}
DISTRICTS = ["Kolar", "Bengaluru", "Mysuru", "Tumakuru", "Chikkaballapur"]
# Shared dataset calendar. Preserve these exact labels in generated files.
SEASON_BY_MONTH = {
    1: "Winter", 2: "Winter", 3: "Summer", 4: "Summer",
    5: "Summer", 6: "Monsoon", 7: "Monsoon", 8: "Monsoon",
    9: "Monsoon", 10: "Post-Monsoon", 11: "Post-Monsoon", 12: "Winter",
}
MARKET_DISTRICTS = {
    f"M{number:03d}": DISTRICTS[(number - 1) // 10]
    for number in range(1, 51)
}


def validate_data(frame, *, training=True, include_price=True):
    """Return a clean copy. Prediction rows must omit the target."""
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise ValueError("Expected a nonempty table")
    if not frame.columns.is_unique:
        raise ValueError("Duplicate column names")
    if not training and TARGET in frame:
        raise ValueError("Do not include demand_kg in prediction inputs")

    required = (INPUTS if include_price else DEMAND_INPUTS) + ([TARGET] if training else [])
    missing = set(required) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    data = frame[required].copy()
    if data.isna().any().any():
        raise ValueError("Missing values in required columns")

    for name in LABELS + IDS:
        if not all(isinstance(value, str) for value in data[name]):
            raise ValueError(f"{name} must contain strings")
        data[name] = data[name].astype(str).str.strip()
        if data[name].eq("").any():
            raise ValueError(f"Blank value in {name}")

    if not data["crop_id"].map(CROPS).eq(data["crop"]).fillna(False).all():
        raise ValueError("Unknown crop_id or mismatched crop")
    districts = data["market_id"].map(MARKET_DISTRICTS)
    if not districts.eq(data["district"]).fillna(False).all():
        raise ValueError("Unknown market_id or mismatched district")

    for name in ["month", *QUANTITIES, TARGET]:
        if name not in required:
            continue
        values = data[name]
        if values.dtype.kind not in "iuf":
            raise ValueError(f"{name} must be numeric")
        if not np.isfinite(values).all() or (values < 0).any():
            raise ValueError(f"{name} must be finite and nonnegative")

    dates = pd.to_datetime(data["date"], format="%Y-%m-%d", errors="coerce")
    if dates.isna().any() or dates.dt.tz is not None:
        raise ValueError("Expected valid dates in YYYY-MM-DD format")
    data["date"] = dates.dt.normalize()
    if not data["month"].eq(dates.dt.month).all():
        raise ValueError("month must match the date")
    expected = dates.dt.month.map(SEASON_BY_MONTH)
    if not data["season"].str.casefold().eq(expected.str.casefold()).all():
        raise ValueError("season must match the date")
    data["season"] = expected
    if training and data.duplicated(subset=["date", *IDS]).any():
        raise ValueError("Duplicate date, crop_id and market_id combination")
    return data


def date_features(frame, include_price=True):
    data = validate_data(frame, training=False, include_price=include_price)
    dates = data.pop("date").dt
    data["year"] = dates.year
    data["weekday"] = dates.day_of_week
    data["day"] = dates.day
    return data


def make_preprocessor(*, include_price=False):
    quantities = QUANTITIES if include_price else ["arrivals_kg"]
    columns = ColumnTransformer([
        ("categories", OneHotEncoder(handle_unknown="ignore"), IDS + LABELS),
        ("numbers", "passthrough", ["year", "month", "day", "weekday", *quantities]),
    ])
    return Pipeline([
        ("dates", FunctionTransformer(date_features, kw_args={"include_price": include_price})),
        ("columns", columns),
    ])
