
"""
Farm2Market Dataset Validator
Checks record counts, schemas, IDs, references and values.
"""

import csv
import json
import math
import sys
from pathlib import Path
from datetime import date

BASE_DIR = Path(__file__).resolve().parent

DISTRICTS = [
    "Kolar",
    "Bengaluru",
    "Mysuru",
    "Tumakuru",
    "Chikkaballapur"
]

CROP_MAP = {
    "C001": ("Tomato", 7),
    "C002": ("Onion", 30),
    "C003": ("Potato", 21)
}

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

CSV_COLUMNS = [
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

errors = []
checks = 0


def check(condition, message):

    global checks

    checks += 1

    if not condition:
        errors.append(message)


def load_json(filename):

    path = BASE_DIR / filename

    try:

        with open(path, encoding="utf-8") as file:
            data = json.load(file)

        check(
            isinstance(data, list),
            f"{filename} must contain an array of objects."
        )

        if not isinstance(data, list):
            return []

        return data

    except Exception as error:

        errors.append(
            f"Unable to read {filename}: {error}"
        )

        return []


def valid_number(value):

    try:

        number = float(value)

        return math.isfinite(number)

    except (TypeError, ValueError):

        return False


def main():

    print("\nFarm2Market Dataset Validation")
    print("=" * 40)

    crops = load_json("crops.json")
    markets = load_json("markets.json")
    transport = load_json("transport.json")
    buyers = load_json("buyers.json")

    # -----------------------------------------
    # RECORD COUNT VALIDATION
    # -----------------------------------------

    check(len(crops) == 3, "Expected 3 crops.")
    check(len(markets) == 50, "Expected 50 markets.")
    check(len(transport) == 50, "Expected 50 transport records.")
    check(len(buyers) == 25, "Expected 25 buyers.")

    # -----------------------------------------
    # CROP VALIDATION
    # -----------------------------------------

    crop_ids = [
        c.get("crop_id")
        for c in crops
        if isinstance(c, dict)
    ]

    check(
        len(crop_ids) == len(set(crop_ids)),
        "Duplicate crop IDs found."
    )

    check(
        set(crop_ids) == set(CROP_MAP),
        "Incorrect crop IDs."
    )

    for crop in crops:

        if not isinstance(crop, dict):
            check(False, "Invalid crop object.")
            continue

        expected = CROP_MAP.get(crop.get("crop_id"))

        check(
            expected is not None
            and crop.get("crop_name") == expected[0]
            and crop.get("shelf_life_days") == expected[1],
            f"Incorrect crop mapping: {crop}"
        )

    # -----------------------------------------
    # MARKET VALIDATION
    # -----------------------------------------

    market_ids = [
        m.get("market_id")
        for m in markets
        if isinstance(m, dict)
    ]

    expected_market_ids = {
        f"M{i:03d}" for i in range(1, 51)
    }

    check(
        len(market_ids) == len(set(market_ids))
        and set(market_ids) == expected_market_ids,
        "Market IDs must uniquely cover M001-M050."
    )

    market_lookup = {
        m["market_id"]: m
        for m in markets
        if isinstance(m, dict) and "market_id" in m
    }

    for market in markets:

        if not isinstance(market, dict):
            check(False, "Invalid market object.")
            continue

        market_id = market.get("market_id", "")

        try:

            number = int(market_id[1:])

            district = DISTRICTS[(number - 1) // 10]

            local_number = (number - 1) % 10 + 1

            expected_name = f"{district} Market {local_number}"

            check(
                market.get("district") == district
                and market.get("market_name") == expected_name,
                f"Incorrect market mapping: {market_id}"
            )

        except (ValueError, IndexError, TypeError):
            check(False, f"Invalid market ID: {market_id}")

        for field in ["latitude", "longitude", "capacity_kg"]:

            check(
                valid_number(market.get(field)),
                f"Invalid {field} in {market_id}"
            )

        if valid_number(market.get("latitude")):
            check(
                -90 <= float(market["latitude"]) <= 90,
                f"Invalid latitude in {market_id}"
            )

        if valid_number(market.get("longitude")):
            check(
                -180 <= float(market["longitude"]) <= 180,
                f"Invalid longitude in {market_id}"
            )

        if valid_number(market.get("capacity_kg")):
            check(
                float(market["capacity_kg"]) > 0,
                f"Invalid capacity in {market_id}"
            )

    # -----------------------------------------
    # TRANSPORT VALIDATION
    # -----------------------------------------

    transport_ids = [
        t.get("market_id")
        for t in transport
        if isinstance(t, dict)
    ]

    check(
        len(transport_ids) == len(set(transport_ids))
        and set(transport_ids) == expected_market_ids,
        "Transport must contain one record per market."
    )

    for item in transport:

        if not isinstance(item, dict):
            check(False, "Invalid transport object.")
            continue

        check(
            item.get("market_id") in market_lookup,
            "Unknown transport market ID."
        )

        for field in [
            "cost_per_kg_per_km",
            "average_speed_kmph"
        ]:

            check(
                valid_number(item.get(field))
                and float(item[field]) > 0,
                f"Invalid transport value: {field}"
            )

    # -----------------------------------------
    # BUYER VALIDATION
    # -----------------------------------------

    buyer_ids = [
        b.get("buyer_id")
        for b in buyers
        if isinstance(b, dict)
    ]

    expected_buyer_ids = {
        f"B{i:03d}" for i in range(1, 26)
    }

    check(
        len(buyer_ids) == len(set(buyer_ids))
        and set(buyer_ids) == expected_buyer_ids,
        "Buyer IDs must uniquely cover B001-B025."
    )

    district_counts = {
        district: 0 for district in DISTRICTS
    }

    allowed_types = {
        "Restaurant",
        "Wholesaler",
        "Processing Unit"
    }

    for buyer in buyers:

        if not isinstance(buyer, dict):
            check(False, "Invalid buyer object.")
            continue

        district = buyer.get("district")

        if district in district_counts:
            district_counts[district] += 1

        check(
            buyer.get("buyer_type") in allowed_types,
            f"Invalid buyer type: {buyer.get('buyer_id')}"
        )

        accepted = buyer.get("accepted_crop_ids")

        check(
            isinstance(accepted, list)
            and len(accepted) > 0
            and set(accepted).issubset(set(CROP_MAP)),
            f"Invalid crop references for {buyer.get('buyer_id')}"
        )

        for field in ["capacity_kg", "price_per_kg"]:

            check(
                valid_number(buyer.get(field))
                and float(buyer[field]) > 0,
                f"Invalid {field} for {buyer.get('buyer_id')}"
            )

        for field in ["latitude", "longitude"]:

            check(
                valid_number(buyer.get(field)),
                f"Invalid {field} for {buyer.get('buyer_id')}"
            )

        if valid_number(buyer.get("latitude")):
            check(
                -90 <= float(buyer["latitude"]) <= 90,
                f"Invalid buyer latitude: {buyer.get('buyer_id')}"
            )

        if valid_number(buyer.get("longitude")):
            check(
                -180 <= float(buyer["longitude"]) <= 180,
                f"Invalid buyer longitude: {buyer.get('buyer_id')}"
            )

    check(
        all(count == 5 for count in district_counts.values()),
        f"Expected five buyers per district: {district_counts}"
    )

    # -----------------------------------------
    # CSV VALIDATION
    # -----------------------------------------

    csv_path = BASE_DIR / "synthetic_demand.csv"

    rows = []

    try:

        with open(
            csv_path,
            "r",
            newline="",
            encoding="utf-8"
        ) as file:

            reader = csv.DictReader(file)

            check(
                reader.fieldnames == CSV_COLUMNS,
                "CSV columns do not match the required schema."
            )

            rows = list(reader)

    except Exception as error:

        errors.append(
            f"Unable to read synthetic_demand.csv: {error}"
        )

    check(
        len(rows) == 5000,
        f"Expected 5000 demand records, found {len(rows)}."
    )

    seen = set()

    for row_number, row in enumerate(rows, start=2):

        try:

            record_date = date.fromisoformat(row["date"])

            check(
                date(2023, 1, 1)
                <= record_date
                <= date(2025, 12, 31),
                f"Invalid date at CSV row {row_number}"
            )

            month = int(row["month"])

            check(
                month == record_date.month,
                f"Month mismatch at row {row_number}"
            )

            check(
                row["season"] == SEASONS[record_date.month],
                f"Season mismatch at row {row_number}"
            )

            check(
                row["crop_id"] in CROP_MAP
                and row["crop"] == CROP_MAP[row["crop_id"]][0],
                f"Crop mismatch at row {row_number}"
            )

            market = market_lookup.get(row["market_id"])

            check(
                market is not None,
                f"Unknown market at row {row_number}"
            )

            if market:

                check(
                    row["market"] == market["market_name"]
                    and row["district"] == market["district"],
                    f"Market reference mismatch at row {row_number}"
                )

            combination = (
                row["date"],
                row["crop_id"],
                row["market_id"]
            )

            check(
                combination not in seen,
                f"Duplicate combination at row {row_number}"
            )

            seen.add(combination)

            for field in [
                "price_per_kg",
                "arrivals_kg",
                "demand_kg"
            ]:

                check(
                    valid_number(row[field]),
                    f"Invalid {field} at row {row_number}"
                )

            if all(
                valid_number(row[field])
                for field in [
                    "price_per_kg",
                    "arrivals_kg",
                    "demand_kg"
                ]
            ):

                check(
                    float(row["price_per_kg"]) > 0
                    and float(row["arrivals_kg"]) >= 0
                    and float(row["demand_kg"]) >= 0,
                    f"Negative or invalid quantity at row {row_number}"
                )

        except Exception as error:

            errors.append(
                f"CSV row {row_number}: {error}"
            )

    # -----------------------------------------
    # FINAL REPORT
    # -----------------------------------------

    print("\nDATASET SUMMARY")
    print("-" * 40)

    print("Demand records:", len(rows))
    print("Markets:", len(markets))
    print("Transport:", len(transport))
    print("Buyers:", len(buyers))
    print("Crops:", len(crops))

    print("\nVALIDATION RESULTS")
    print("-" * 40)

    print("Checks performed:", checks)
    print("Issues found:", len(errors))

    if errors:

        print("\nVALIDATION FAILED")

        for error in errors[:30]:
            print("-", error)

        sys.exit(1)

    else:

        print("\nVALIDATION PASSED")
        print("All dataset checks completed successfully.")


if __name__ == "__main__":
    main()
