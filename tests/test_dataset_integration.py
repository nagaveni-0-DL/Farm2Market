"""Exercise the checked-in catalogues and CSV using the application defaults."""

from pathlib import Path

import pandas as pd

from backend.app import app
from ml.preprocessing import IDS, validate_data
from ml.train_model import DATA_PATH, chronological_split


DATA = Path(__file__).resolve().parents[1] / "data"


def test_phase_4b_split():
    frame = validate_data(pd.read_csv(DATA_PATH))
    train, test = chronological_split(frame)
    assert (len(train), len(test)) == (3976, 1024)
    assert train.date.max() == pd.Timestamp("2025-05-24")
    assert test.date.min() == pd.Timestamp("2025-05-25")
    assert set(train.date).isdisjoint(test.date)


def test_default_dataset_paths_and_references():
    assert app.config["DATA_DIR"] == DATA
    assert DATA_PATH == DATA / "synthetic_demand.csv"
    frame = validate_data(pd.read_csv(DATA_PATH, dtype={name: str for name in IDS}))
    assert len(frame) == 5000

    with app.test_client() as client:
        crops = client.get("/api/crops")
        markets = client.get("/api/markets")
        kolar = client.get("/api/markets?district=Kolar")

    assert crops.status_code == markets.status_code == kolar.status_code == 200
    assert len(crops.json) == 3
    assert len(markets.json) == 50
    assert len(kolar.json) == 10
    assert kolar.json == [row for row in markets.json if row["district"] == "Kolar"]
    assert set(zip(frame.crop_id, frame.crop)) == {
        (row["crop_id"], row["crop_name"]) for row in crops.json
    }
    assert set(zip(frame.market_id, frame.market, frame.district)) == {
        (row["market_id"], row["market_name"], row["district"]) for row in markets.json
    }
