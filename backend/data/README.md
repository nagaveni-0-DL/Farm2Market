
# Farm2Market Dataset

## Dataset Files

| File | Records | Description |
|---|---:|---|
| synthetic_demand.csv | 5000 | Historical demand data |
| markets.json | 50 | Market master data |
| transport.json | 50 | Transport information |
| buyers.json | 25 | Buyer information |
| crops.json | 3 | Crop master data |

## CSV Schema

date, crop_id, crop, district, market_id, market,
month, season, price_per_kg, arrivals_kg, demand_kg

### Units

- price_per_kg: INR per kg
- arrivals_kg: Kilograms
- demand_kg: Kilograms

## JSON Schemas

### markets.json

market_id, market_name, district, latitude,
longitude, capacity_kg

### transport.json

market_id, cost_per_kg_per_km,
average_speed_kmph

### buyers.json

buyer_id, buyer_name, buyer_type, district,
latitude, longitude, accepted_crop_ids,
capacity_kg, price_per_kg

### crops.json

crop_id, crop_name, shelf_life_days

## Crop Mapping

- C001: Tomato — 7 days
- C002: Onion — 30 days
- C003: Potato — 21 days

## Market Mapping

- M001–M010: Kolar
- M011–M020: Bengaluru
- M021–M030: Mysuru
- M031–M040: Tumakuru
- M041–M050: Chikkaballapur

Each district contains 10 markets.

## Buyer Information

Buyer IDs: B001–B025.

Each district contains five buyers.

Allowed buyer types:

- Restaurant
- Wholesaler
- Processing Unit

## Seasonal Mapping

- Winter: December–February
- Summer: March–May
- Monsoon: June–September
- Post-Monsoon: October–November

## Synthetic Data Assumptions

1. All generated records are simulated, not real market records.
2. Random seed is fixed at 42.
3. Historical dates range from 2023 to 2025.
4. Demand uses crop-specific baseline values.
5. Seasonal and district factors influence demand.
6. Market variation and random noise are included.
7. Arrivals are generated independently from demand.
8. Demand is not calculated as a fixed percentage of arrivals.
9. Market and buyer coordinates are simulated around approximate district centres.
10. Market and buyer capacities represent daily limits.
11. Prices are represented in INR per kg.
12. Transport rates are represented in INR per kg per km.

These assumptions are intended for development,
testing and demonstration.

## Generation Instructions

Run from the project root:

```bash
python backend/data/generate_dataset.py
```

## Validation Instructions

Run:

```bash
python backend/data/validate_dataset.py
```

The validator checks:

- Record counts
- JSON structure
- CSV schema
- Crop and market references
- Unique IDs
- Buyer distribution
- Seasonal mapping
- Numeric values
- Duplicate combinations
- Missing or invalid values
