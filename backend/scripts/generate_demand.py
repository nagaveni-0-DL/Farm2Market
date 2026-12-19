
import pandas as pd
import numpy as np
from pathlib import Path

# Reproducibility
np.random.seed(42)

# Project paths
BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Crop mapping
crops = {
    "C001": {"name": "Tomato", "base_price": 25, "shelf_life": 7},
    "C002": {"name": "Onion", "base_price": 30, "shelf_life": 30},
    "C003": {"name": "Potato", "base_price": 22, "shelf_life": 21}
}

# District and market mapping
districts = {
    "Kolar": ("M001", "M010"),
    "Bengaluru": ("M011", "M020"),
    "Mysuru": ("M021", "M030"),
    "Tumakuru": ("M031", "M040"),
    "Chikkaballapur": ("M041", "M050")
}

# Season mapping
def get_season(month):
    if month in [12, 1, 2]:
        return "Winter"
    elif month in [3, 4, 5]:
        return "Summer"
    elif month in [6, 7, 8, 9]:
        return "Monsoon"
    else:
        return "Post-Monsoon"

# Seasonal price variations
season_price = {
    "Winter": 0.95,
    "Summer": 1.15,
    "Monsoon": 1.30,
    "Post-Monsoon": 1.05
}

# Generate all valid date-crop-market combinations
dates = pd.date_range("2023-01-01", "2025-12-31")

combinations = []

for date in dates:
    for crop_id, crop_info in crops.items():
        for district, (start, end) in districts.items():
            for market_num in range(int(start[1:]), int(end[1:]) + 1):
                combinations.append({
                    "date": date,
                    "crop_id": crop_id,
                    "crop": crop_info["name"],
                    "district": district,
                    "market_id": f"M{market_num:03d}",
                    "market": f"{district} Market {market_num - int(start[1:]) + 1}"
                })

# Randomly select 5000 unique combinations
selected_indices = np.random.choice(
    len(combinations), size=5000, replace=False
)

records = []

for index in selected_indices:
    item = combinations[index]

    date = item["date"]
    crop_id = item["crop_id"]
    crop_info = crops[crop_id]

    month = date.month
    season = get_season(month)

    # Market and crop variation
    market_factor = np.random.uniform(0.85, 1.20)
    seasonal_factor = season_price[season]

    # Generate price
    price = (
        crop_info["base_price"]
        * seasonal_factor
        * market_factor
        * np.random.uniform(0.85, 1.15)
    )

    # Generate arrivals
    arrivals = np.random.randint(500, 15001)

    # Generate demand using multiple factors
    seasonal_demand = np.random.uniform(0.75, 1.25)
    market_demand = np.random.uniform(0.80, 1.20)
    price_effect = np.random.uniform(0.85, 1.15)

    demand = (
        arrivals
        * seasonal_demand
        * market_demand
        * price_effect
        * np.random.uniform(0.75, 1.15)
    )

    records.append({
        "date": date.strftime("%Y-%m-%d"),
        "crop_id": crop_id,
        "crop": item["crop"],
        "district": item["district"],
        "market_id": item["market_id"],
        "market": item["market"],
        "month": month,
        "season": season,
        "price_per_kg": round(price, 2),
        "arrivals_kg": int(arrivals),
        "demand_kg": int(max(1, round(demand)))
    })

# Create DataFrame
df = pd.DataFrame(records)

# Save CSV
output_path = DATA_DIR / "synthetic_demand.csv"
df.to_csv(output_path, index=False)

# Validation
assert len(df) == 5000
assert not df.isnull().any().any()
assert not df.duplicated(
    subset=["date", "crop_id", "market_id"]
).any()
assert (df["price_per_kg"] > 0).all()
assert (df["arrivals_kg"] > 0).all()
assert (df["demand_kg"] > 0).all()

print("Dataset generated successfully!")
print("Total records:", len(df))
print("Saved at:", output_path)
print("\nFirst five records:")
print(df.head())
