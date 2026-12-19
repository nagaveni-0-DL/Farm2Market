# Farm2Market synthetic datasets

This directory is the canonical source for development, testing and demonstration.
Keep the submitted files in Git. The [data contract](../docs/data_contract.md)
describes API usage. Prices are INR/kg, capacities are kg/day, speeds are km/h
and transport rates are INR per kilogram per kilometre.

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
7. Arrivals use separate noise and share crop and season effects with demand.
8. Demand is not calculated as a fixed percentage of arrivals.
9. Market and buyer coordinates are simulated around approximate district centres.
10. Market and buyer capacities represent daily limits.
11. Prices are represented in INR per kg.
12. Transport rates are represented in INR per kg per km.

These assumptions are intended for development,
testing and demonstration.

## Quality limitations

Demand combines a crop baseline, seasonal and district multipliers and random
variation. The market factor is redrawn for each row, so it does not represent
persistent individual-market characteristics. The sample covers 5,000 of
164,400 possible date–crop–market combinations. Missing observations do not
mean zero demand. No real-world validation has been performed.

**Potential target leakage.** The generator raises price using a shortage term
derived from demand and arrivals. Demand exceeds arrivals in 1,338 rows.
At inference time both expected price and arrivals are user-provided
assumptions. On the same synthetic holdout, removing price increased MAE
by 20.65 kg. This difference does not isolate the effect of leakage. The
deployed forest excludes price. See the [comparison](../reports/demand/README.md).

**Daily capacity.** Across 4,840 observed market-days, five summed arrivals
exceed the daily capacity and one summed demand exceeds it. All figures below
are in kilograms. The input values remain unchanged. Allocation must account
for shared capacity across crops.

| Date | Market | Arrivals | Demand | Daily capacity |
| --- | --- | ---: | ---: | ---: |
| 2023-06-17 | M005 | 21,833.43 | 13,450.23 | 19,500 |
| 2024-07-11 | M005 | 23,094.15 | 17,691.30 | 19,500 |
| 2024-10-26 | M015 | 26,340.42 | 25,181.18 | 20,500 |
| 2025-02-03 | M035 | 18,516.37 | 14,924.44 | 18,500 |
| 2025-06-20 | M015 | 21,018.09 | 19,045.27 | 20,500 |

## Generation Instructions

The canonical generator overwrites all five files. Only run it for deliberate
regeneration. Validation and application startup use the submitted files directly.

Run from the project root:

```powershell
.\.venv\Scripts\python.exe data/generate_dataset.py
```

## Validation Instructions

Structural validation does not assess target leakage or aggregate capacity.

Run:

```powershell
.\.venv\Scripts\python.exe data/validate_dataset.py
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
