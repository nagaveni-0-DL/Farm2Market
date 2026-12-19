import joblib
import numpy as np
import pandas as pd
import pytest

from ml.evaluate import evaluate, print_results
from ml.predict import predict_demand
from ml.preprocessing import DEMAND_INPUTS, INPUTS, TARGET, date_features, validate_data
from ml.train_model import build_pipeline, chronological_split, train_model


@pytest.fixture
def sample():
    rows = []
    for day in range(1, 11):
        for index, crop in enumerate(["Tomato", "Onion", "Potato"], start=1):
            rows.append({
                "date": f"2026-01-{day:02d}",
                "crop_id": f"C{index:03d}",
                "crop": crop,
                "district": "Kolar" if day <= 8 else "Bengaluru",
                "market_id": "M001" if day <= 8 else "M011",
                "market": "Kolar Market 1" if day <= 8 else "Bengaluru Market 1",
                "month": 1,
                "season": "Winter",
                "price_per_kg": 20.5,
                "arrivals_kg": 100 + day,
                "demand_kg": 80 + day * index,
            })
    return pd.DataFrame(rows)


def test_features_and_split(sample):
    train, test = chronological_split(validate_data(sample.iloc[::-1]))
    assert (len(train), len(test)) == (24, 6)
    assert train.date.max() < test.date.min()
    features = date_features(train[INPUTS])
    assert features.iloc[0]["year"] == 2026
    assert features.iloc[0]["weekday"] == 3
    assert TARGET not in features
    with pytest.raises(ValueError, match="distinct dates"):
        chronological_split(train.iloc[:2])


@pytest.mark.parametrize("column,value", [
    ("date", "2026-02-30"), ("month", 2), ("price_per_kg", -1),
    ("arrivals_kg", np.inf), ("crop", "  "), ("market", None),
    ("district", 42), ("season", False), ("price_per_kg", "cheap"),
    ("crop_id", True), ("arrivals_kg", np.nan),
    ("crop_id", 1), ("market_id", 1), ("crop_id", "C004"),
    ("market_id", "M000"), ("market_id", "M051"), ("market_id", "M1"),
    ("crop", "Potato"), ("district", "Tumakuru"),
    ("season", "Summer"),
])
def test_invalid_prediction(sample, column, value, tmp_path):
    record = sample[INPUTS].iloc[0].to_dict()
    record[column] = value
    with pytest.raises(ValueError):
        predict_demand(record, tmp_path / "unused.joblib")


def test_bad_training_data(sample):
    with pytest.raises(ValueError, match="Missing columns"):
        validate_data(sample.drop(columns="season"))
    with pytest.raises(ValueError, match="Duplicate"):
        validate_data(pd.concat([sample, sample]))
    with pytest.raises(ValueError, match=TARGET):
        validate_data(sample.assign(demand_kg=-2))
    with pytest.raises(ValueError, match=TARGET):
        predict_demand(sample.iloc[0].to_dict())


@pytest.mark.parametrize("first,district", [
    (1, "Kolar"), (11, "Bengaluru"), (21, "Mysuru"),
    (31, "Tumakuru"), (41, "Chikkaballapur"),
])
def test_market_ranges(sample, first, district):
    ids = [f"M{i:03d}" for i in range(first, first + 10)]
    rows = sample.iloc[:10].assign(market_id=ids, district=district, market=ids)
    assert validate_data(rows)["market_id"].tolist() == ids


def test_season_calendar(sample):
    seasons = ["Winter"] * 2 + ["Summer"] * 3 + ["Monsoon"] * 4
    seasons += ["Post-Monsoon", "Post-Monsoon", "Winter"]
    months = range(1, 13)
    rows = sample.iloc[:12].assign(
        date=[f"2026-{month:02d}-01" for month in months],
        month=months, season=[s.lower() for s in seasons],
    )
    assert validate_data(rows)["season"].tolist() == seasons


def test_duplicate_key_ignores_measurements(sample):
    changed = sample.iloc[:1].assign(demand_kg=999, price_per_kg=10)
    with pytest.raises(ValueError, match="Duplicate"):
        validate_data(pd.concat([sample, changed]))
    other = changed.assign(market_id="M002", market="Kolar Market 2")
    assert len(validate_data(pd.concat([sample, other]))) == len(sample) + 1


def test_training_and_reload(sample, tmp_path):
    path = tmp_path / "demand.joblib"
    model, metrics = train_model(sample.assign(target_copy=sample[TARGET]), path)
    assert all(np.isfinite(value) for value in metrics.values())
    assert model["forest"].random_state == 42
    columns = model["preprocess"]["columns"]
    names = columns.get_feature_names_out()
    assert "categories__market_id_M001" in names
    assert "categories__market_id_M011" not in names
    assert not any(TARGET in name for name in names)
    assert not any("target_copy" in name for name in names)

    row = sample[INPUTS].tail(1)
    assert TARGET not in row
    expected = model.predict(row)[0]
    assert expected >= 0
    assert joblib.load(path).predict(row)[0] == pytest.approx(expected)
    assert predict_demand(row.iloc[0].to_dict(), path) == pytest.approx(expected)


def test_price_ablation(sample):
    a = build_pipeline(include_price=True)
    b = build_pipeline(include_price=False)
    assert a["forest"].get_params() == b["forest"].get_params()
    assert set(INPUTS) - set(DEMAND_INPUTS) == {"price_per_kg"}
    for model, features in [(a, INPUTS), (b, DEMAND_INPUTS)]:
        model.fit(sample[features], sample[TARGET])
        names = model["preprocess"]["columns"].get_feature_names_out()
        assert ("numbers__price_per_kg" in names) == (model is a)
        assert model["forest"].n_features_in_ == len(names)
        assert not any(TARGET in name for name in names)


def test_deployment_roundtrip(sample, tmp_path):
    path = tmp_path / "selected.joblib"
    train_model(sample, path)
    saved = joblib.load(path)
    assert list(saved.feature_names_in_) == DEMAND_INPUTS
    predictions = saved.predict(sample[DEMAND_INPUTS])
    assert np.isfinite(predictions).all() and (predictions >= 0).all()
    record = sample[INPUTS].iloc[0].to_dict()
    for price in (0, 1000):
        assert predict_demand(dict(record, price_per_kg=price), path) == predictions[0]


def test_synthetic_metrics(capsys):
    metrics = evaluate([1, 3], [1, 1])
    assert metrics == {"MAE (kg)": 1, "RMSE (kg)": pytest.approx(np.sqrt(2)), "R²": -1}
    print_results(metrics)
    assert "Synthetic-data performance" in capsys.readouterr().out
    assert evaluate([1], [1])["R²"] is None
