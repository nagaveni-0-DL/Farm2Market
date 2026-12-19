
"""
Farm2Market Dataset Generator
Generates all master datasets and 5,000 historical demand records.
Random seed: 42
"""

import csv
import json
import random
from pathlib import Path
from datetime import date, timedelta

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

SEED = 42
RECORD_COUNT = 5000

BASE_DIR = Path(__file__).resolve().parent

rng = random.Random(SEED)

# --------------------------------------------------
# CROP MASTER DATA
# --------------------------------------------------

CROPS = [
    {
        "crop_id": "C001",
        "crop_name": "Tomato",
        "shelf_life_days": 7
    },
    {
        "crop_id": "C002",
        "crop_name": "Onion",
        "shelf_life_days": 30
    },
    {
        "crop_id": "C003",
        "crop_name": "Potato",
        "shelf_life_days": 21
    }
]

# --------------------------------------------------
# DISTRICT COORDINATES
# Approximate district centre coordinates
# --------------------------------------------------

DISTRICTS = {
    "Kolar": (13.1367, 78.1292),
    "Bengaluru": (12.9716, 77.5946),
    "Mysuru": (12.2958, 76.6394),
    "Tumakuru": (13.3379, 77.1173),
    "Chikkaballapur": (13.4355, 78.0570)
}

# --------------------------------------------------
# SEASON MAPPING
# --------------------------------------------------

SEASONS = {
    12: "Winter",
    1: "Winter",
    2: "Winter",
    3: "Summer",
    4: "Summer",
    5: "Summer",
    6: "Monsoon",
    7: "Monsoon",
    8: "Monsoon",
    9: "Monsoon",
    10: "Post-Monsoon",
    11: "Post-Monsoon"
}

# Crop-specific baseline values
DEMAND_BASE = {
    "C001": 5200,
    "C002": 6100,
    "C003": 6800
}

ARRIVAL_BASE = {
    "C001": 7200,
    "C002": 7600,
    "C003": 8500
}

PRICE_BASE = {
    "C001": 30.0,
    "C002": 34.0,
    "C003": 26.0
}

# --------------------------------------------------
# GENERATE MARKETS
# --------------------------------------------------

def generate_markets():

    markets = []

    for district_index, (district, coordinates) in enumerate(DISTRICTS.items()):

        base_lat, base_lon = coordinates

        for local_no in range(1, 11):

            market_no = district_index * 10 + local_no

            market = {
                "market_id": f"M{market_no:03d}",
                "market_name": f"{district} Market {local_no}",
                "district": district,
                "latitude": round(
                    base_lat + rng.uniform(-0.105, 0.105), 6
                ),
                "longitude": round(
                    base_lon + rng.uniform(-0.105, 0.105), 6
                ),
                "capacity_kg": rng.randrange(18000, 55001, 500)
            }

            markets.append(market)

    return markets


# --------------------------------------------------
# GENERATE TRANSPORT DATA
# --------------------------------------------------

def generate_transport(markets):

    transport = []

    for market in markets:

        transport.append({
            "market_id": market["market_id"],
            "cost_per_kg_per_km": round(
                rng.uniform(0.012, 0.042), 4
            ),
            "average_speed_kmph": round(
                rng.uniform(24, 48), 1
            )
        })

    return transport


# --------------------------------------------------
# GENERATE BUYERS
# --------------------------------------------------

def generate_buyers():

    buyers = []

    buyer_types = [
        "Restaurant",
        "Wholesaler",
        "Processing Unit"
    ]

    for district, coordinates in DISTRICTS.items():

        base_lat, base_lon = coordinates

        for local_no in range(1, 6):

            buyer_number = len(buyers) + 1

            buyer_type = buyer_types[
                (local_no - 1) % 3
            ]

            accepted_crops = sorted(
                rng.sample(
                    ["C001", "C002", "C003"],
                    rng.randint(1, 3)
                )
            )

            buyer = {
                "buyer_id": f"B{buyer_number:03d}",
                "buyer_name": f"{district} Buyer {local_no}",
                "buyer_type": buyer_type,
                "district": district,
                "latitude": round(
                    base_lat + rng.uniform(-0.09, 0.09), 6
                ),
                "longitude": round(
                    base_lon + rng.uniform(-0.09, 0.09), 6
                ),
                "accepted_crop_ids": accepted_crops,
                "capacity_kg": rng.randrange(500, 12001, 250),
                "price_per_kg": round(
                    rng.uniform(18, 58), 2
                )
            }

            buyers.append(buyer)

    return buyers


# --------------------------------------------------
# GENERATE HISTORICAL DEMAND
# --------------------------------------------------

def generate_demand(markets):

    start_date = date(2023, 1, 1)
    end_date = date(2025, 12, 31)

    all_dates = []

    current_date = start_date

    while current_date <= end_date:

        all_dates.append(current_date)

        current_date += timedelta(days=1)

    # Create unique date-crop-market combinations
    combinations = [
        (d, crop, market)
        for d in all_dates
        for crop in CROPS
        for market in markets
    ]

    selected = rng.sample(
        combinations,
        RECORD_COUNT
    )

    rows = []

    seasonal_demand = {
        "Winter": 1.04,
        "Summer": 0.94,
        "Monsoon": 1.08,
        "Post-Monsoon": 1.00
    }

    seasonal_price = {
        "Winter": 1.00,
        "Summer": 1.12,
        "Monsoon": 1.08,
        "Post-Monsoon": 0.97
    }

    district_factor = {
        "Kolar": 1.05,
        "Bengaluru": 1.18,
        "Mysuru": 0.98,
        "Tumakuru": 1.00,
        "Chikkaballapur": 0.93
    }

    arrival_season_factor = {
        "Winter": 1.03,
        "Summer": 0.92,
        "Monsoon": 1.10,
        "Post-Monsoon": 1.00
    }

    crop_factor = {
        "C001": 1.00,
        "C002": 1.08,
        "C003": 1.15
    }

    for current_date, crop, market in selected:

        crop_id = crop["crop_id"]
        month = current_date.month

        season = SEASONS[month]

        # Independent market variation
        market_factor = rng.uniform(0.82, 1.20)

        # Demand calculation
        demand = (
            DEMAND_BASE[crop_id]
            * seasonal_demand[season]
            * district_factor[market["district"]]
            * market_factor
            * rng.uniform(0.78, 1.24)
        )

        # Arrivals are generated independently from demand
        arrivals = (
            ARRIVAL_BASE[crop_id]
            * rng.uniform(0.62, 1.38)
            * arrival_season_factor[season]
            * rng.uniform(0.88, 1.12)
        )

        # Price variation based on season and market conditions
        shortage_factor = max(
            0,
            demand - arrivals
        ) / max(arrivals, 1)

        price = (
            PRICE_BASE[crop_id]
            * seasonal_price[season]
            * (1 + shortage_factor * 0.18)
            * rng.uniform(0.88, 1.15)
            * crop_factor[crop_id] ** 0.08
        )

        rows.append({
            "date": current_date.isoformat(),
            "crop_id": crop_id,
            "crop": crop["crop_name"],
            "district": market["district"],
            "market_id": market["market_id"],
            "market": market["market_name"],
            "month": month,
            "season": season,
            "price_per_kg": round(price, 2),
            "arrivals_kg": round(arrivals, 2),
            "demand_kg": round(demand, 2)
        })

    rows.sort(
        key=lambda x: (
            x["date"],
            x["market_id"],
            x["crop_id"]
        )
    )

    return rows


# --------------------------------------------------
# SAVE JSON FILES
# --------------------------------------------------

def save_json(filename, data):

    file_path = BASE_DIR / filename

    with open(file_path, "w", encoding="utf-8") as file:

        json.dump(
            data,
            file,
            indent=4
        )


# --------------------------------------------------
# SAVE CSV FILE
# --------------------------------------------------

def save_csv(filename, data):

    file_path = BASE_DIR / filename

    columns = [
        "date",
        "crop_id",
        "crop",
        "district",
        "market_id",
        "market",
        "month",
        "season",
        "price_per_kg",
        "arrivals_kg",
        "demand_kg"
    ]

    with open(
        file_path,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=columns
        )

        writer.writeheader()
        writer.writerows(data)


# --------------------------------------------------
# MAIN FUNCTION
# --------------------------------------------------

def main():

    print("Generating Farm2Market datasets...")

    markets = generate_markets()

    transport = generate_transport(markets)

    buyers = generate_buyers()

    demand = generate_demand(markets)

    save_json("crops.json", CROPS)

    save_json("markets.json", markets)

    save_json("transport.json", transport)

    save_json("buyers.json", buyers)

    save_csv("synthetic_demand.csv", demand)

    print("\nDataset generation successful!")

    print("Demand records:", len(demand))
    print("Markets:", len(markets))
    print("Transport records:", len(transport))
    print("Buyers:", len(buyers))
    print("Crops:", len(CROPS))

    print("\nAll files saved inside:", BASE_DIR)


if __name__ == "__main__":
    main()
