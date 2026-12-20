# Farm2Market data and API contract

Development data is synthetic. No real-world accuracy is implied. Examples
below are illustrative and do not represent production records or predictions.

## Shared identifiers

Use string IDs with leading zeros across all files that reference these entities.

| Crop ID | Crop name | Assumed shelf life (days) |
| --- | --- | ---: |
| C001 | Tomato | 7 |
| C002 | Onion | 30 |
| C003 | Potato | 21 |

| Market IDs | District | Names in ascending ID order |
| --- | --- | --- |
| M001–M010 | Kolar | Kolar Market 1 through Kolar Market 10 |
| M011–M020 | Bengaluru | Bengaluru Market 1 through Bengaluru Market 10 |
| M021–M030 | Mysuru | Mysuru Market 1 through Mysuru Market 10 |
| M031–M040 | Tumakuru | Tumakuru Market 1 through Tumakuru Market 10 |
| M041–M050 | Chikkaballapur | Chikkaballapur Market 1 through Chikkaballapur Market 10 |

Use Winter for December–February, Summer for March–May, Monsoon for
June–September and Post-Monsoon for October–November. Preserve capitalization.

## Files under data/

All four JSON files use top-level arrays of objects. In datasets and API
payloads, `capacity_kg` is a daily limit in kilograms, `price_per_kg` is INR
per kilogram and `cost_per_kg_per_km` is INR per kilogram per kilometre.

- **synthetic_demand.csv** uses the header below. Each date, crop ID and
  market ID combination is unique. Use YYYY-MM-DD and the matching numeric
  month (1–12). Price, arrivals and demand must be finite and nonnegative.
  Price and arrivals are assumed known when predicting.

  ```csv
  date,crop_id,crop,district,market_id,market,month,season,price_per_kg,arrivals_kg,demand_kg
  ```

- **crops.json** records contain crop_id, crop_name and shelf_life_days.
- **markets.json** records contain market_id, market_name, district,
  latitude, longitude and capacity_kg.
- **transport.json** contains 50 records with `market_id`,
  `cost_per_kg_per_km` and `average_speed_kmph` (kilometres per hour).
- **buyers.json** contains 25 records with `buyer_id`, `buyer_name`,
  `buyer_type`, `district`, `latitude`, `longitude`, `accepted_crop_ids`,
  `capacity_kg` and `price_per_kg`. Allowed buyer types are `Restaurant`,
  `Wholesaler` and `Processing Unit`. Use the shared crop IDs in `accepted_crop_ids`.

Phase 2 reads the crop and market catalogues only. It checks unique IDs,
matching names, the shelf lives above, market districts, nonnegative capacity
and geographic coordinate ranges. It does not enforce daily usage limits
or validate transport and buyer records.

## Harvest analysis service

Send `POST /api/analyze-harvest` with `Content-Type: application/json`.
The response is the direct result of `backend.services.harvest_service.analyze_harvest`.
The five required fields are `crop_id` (catalogue string), `harvest_kg`
(nonnegative number), `harvest_date` (string), `remaining_shelf_life_days`
(number) and `farm` (object with district string and numeric latitude
from −90 to 90 and longitude from −180 to 180). The optional fields
are `market_ids` (string array) and `market_inputs` (object keyed by ID).
Use JSON numbers, never numeric strings or booleans. Unknown top-level
fields and unknown override fields are rejected. Example with both options:

```json
{
  "crop_id": "C001",
  "harvest_kg": 10000,
  "harvest_date": "2026-10-05",
  "farm": {"district": "Kolar", "latitude": 13.1367, "longitude": 78.1292},
  "remaining_shelf_life_days": 3,
  "market_ids": ["M001", "M011"],
  "market_inputs": {
    "M001": {"price_per_kg": 30, "arrivals_kg": 7200},
    "M011": {"demand_already_met_kg": 200, "existing_capacity_usage_kg": 3000}
  }
}
```

Omit both optional fields `market_ids` and `market_inputs` for all markets
with automatic estimates. A subset must be nonempty, unique and known.
Overrides may cover any selected IDs and never restrict the candidate set by
themselves. Each of the four numeric market fields is independently optional,
finite and nonnegative. Coordinates must be in range, the farm district in
the project list and the harvest date ISO YYYY-MM-DD. Life may be fractional
from zero (expired) to the crop default in days. Harvest may be zero, with
at most four decimal places in kg. No client-supplied target is accepted.

### Inputs and provenance

- `data_service.load_transport(market_ids, required_ids)` checks unique IDs,
  catalogue references, selected market coverage, nonnegative finite rates
  and positive finite speeds against data/transport.json.
- `market_estimates.historical_inputs(crop_id, analysis_date, markets)`
  takes a Python date and catalogue rows. It reads the root CSV once, using
  only records strictly before the date for that crop. It takes separate
  price and arrival medians in the first nonempty group below. Demand is
  never an estimator input.

| Fallback level | Matching fields |
| --- | --- |
| 1 | Crop, market and season |
| 2 | Crop and market |
| 3 | Crop, district and season |
| 4 | Crop and district |
| 5 | Crop across all markets |

- Each result includes `source`, `scope`, `sample_count`, `fallback_level`
  and per-field `sources` after overrides. Historical synthetic values are
  not live quotes. User values replace only specified fields. Complete
  overrides have zero historical samples and no level. Missing estimates
  are null and exclude a market unless supplied explicitly.
- `ml.predict.predict_batch(records, model_path)` takes complete prediction
  records, loads Model B once and returns finite nonnegative kg in input
  order. It drops price before prediction. The single-market API is unchanged.
- Remaining demand is max(0, forecast minus crop demand already met).
  Remaining capacity is max(0, daily limit minus all-crop usage). Use the
  same date and exclude this shipment. Missing commitments are explicitly
  marked assumed_zero. Forecast arrivals are never subtracted. The limits
  are simulated, not confirmed orders or space.

### Result contract

The service returns a JSON-compatible dictionary. Join per-market details
by market_id. See [allocation review](allocation_review.md) for the formulas.

| Key | Meaning |
| --- | --- |
| status | complete, partial, no_eligible_markets or estimates_unavailable |
| harvest | Crop ID/name, date, farm, remaining days and accepted kg |
| synthetic_data, warnings | Simulation flag, missing commitments and model/route caveats |
| market_inputs | ID-keyed prices, arrivals, sources, commitments, predicted and remaining demand, daily and remaining capacity |
| ranked_markets | Eligible scores, routes, travel times, unit costs, prices and remaining limits |
| excluded_markets | IDs and reasons (estimate_unavailable, no_remaining_demand, no_remaining_capacity, shelf_life_exhausted, nonpositive_net_price) |
| fixed, greedy | Same eligible limits, per-market shipment kg, gross INR, freight INR, net INR and totals |
| comparison | Greedy minus fixed differences in allocated and unallocated kg, gross, freight and net INR |
| unallocated_kg, surplus_input | Greedy balance and handoff containing crop_id, crop_name, harvest_date, farm, remaining_shelf_life_days and unallocated_kg |

Zero remaining intake, transit at least as long as remaining life and
nonpositive unit margin exclude a market before normalization. If no market
qualifies both balances equal the entire harvest. If all forecasts lack inputs
the separate estimates_unavailable status explains why. Invalid requests
raise ValueError. Missing or invalid catalogues, transport, history or model
raise ServiceUnavailable with a resource-specific message. The original
status, fixed, greedy, comparison, unallocated_kg and surplus_input keys
still describe the primary stage. No data writes or reservations occur.

## Surplus and alternative buyers

`analyze_harvest(request, *, surplus_config=SurplusConfig())` passes the
original greedy `surplus_input`, total harvest kg and validated market
transport profiles to `backend.services.surplus_service.analyze_surplus`.
Only the greedy balance may be allocated to buyers. The fixed strategy is
a comparison and never contributes quantity or revenue to the combined result.

### Assessment and configuration

The incoming surplus must be between zero and the harvest inclusive, with
at most four decimal places in kg. Surplus percentage is 100 times initial
surplus divided by harvest. Remaining days must be finite and within the
crop's simulated shelf life. Risk describes the balance before buyer matching.

| Condition in priority order | Risk |
| --- | --- |
| No surplus | none |
| Zero remaining days | expired |
| Up to 1 day | high |
| Above 1 through 3 days | medium |
| More than 3 days | low |

These thresholds are simulation settings, not a food safety assessment.
Supply a `SurplusConfig` from `backend.services.surplus_service` as a
keyword argument to the Python service to change the thresholds or transport
inputs. Require 0 ≤ high_risk_days < medium_risk_days. Both transport
parameters are optional and independently configurable.

```python
from backend.services.surplus_service import SurplusConfig

settings = SurplusConfig(high_risk_days=0.5, medium_risk_days=2,
                         cost_per_kg_per_km=0.03, average_speed_kmph=35)
result = analyze_harvest(request, surplus_config=settings)
```

### Catalogue, transport and ranking

The 25 buyer rows contain no buyer-specific speeds or transport rates.
Defaults are the separate medians across all 50 validated market transport
profiles, currently 0.0271 INR/kg/km and 35.5 km/h. They remain assumptions
even when explicitly overridden. Rates must be finite and nonnegative and
speeds finite and positive. The response records each value and its source.

Buyer IDs must be unique nonzero B-prefixed three-digit IDs. Validate names,
types, districts, latitude and longitude bounds, nonempty unique accepted
crop ID lists and finite nonnegative prices and capacities. Invalid buyer
catalogues raise ServiceUnavailable when surplus requires matching.
No-surplus cases skip the buyer catalogue and have no transport assumptions.

Each buyer's daily capacity is assumed fully available in this simulation.
Skip incompatible crops, capacity below one 0.0001 kg unit, transit time
greater than or equal to remaining lifetime and nonpositive unit margin.
Haversine distance is straight-line surface distance. Eligibility compares
distance against speed × remaining days × 24 before rounding travel hours.
Travel hours = km / speed. Freshness is the remaining fraction of shelf
life after travel. Each shipment starts independently at the farm.

Rank by descending estimated net price per kg (price minus distance × rate),
then descending freshness, ascending distance and ascending buyer ID. Give
each eligible buyer the lesser of remaining surplus and floored capacity
in integer units. Skip a shipment if net revenue rounds to zero or below.
Gross = quantity × price. Freight = quantity × km × rate. Net = gross minus
freight. Four-decimal INR estimates omit other costs, waiting and route
constraints. These recommendations do not confirm prices, orders or sales.

### Additional result fields

- `surplus` includes status (no_surplus, recovered, partial or no_eligible_buyers),
  initial_surplus_kg, surplus_percentage, remaining_shelf_life_days,
  spoilage_risk, eligible_buyer_count, allocated_kg, remaining_surplus_kg,
  recovery_percentage, total_gross_revenue, total_transport_cost,
  total_net_revenue, ranked_buyers, allocations, excluded_buyers and assumptions.
  Recovery percentage is 100 × buyer allocation / initial surplus. Both
  percentage calculations return zero when their denominator is zero.
- Allocations list actual recommended shipments in priority order with
  buyer_id, buyer_name, buyer_type, district, capacity_kg, allocated_kg,
  distance_km, travel_time_hours, freshness_score, price_per_kg,
  net_price_per_kg, gross_revenue, transport_cost and net_revenue.
  Excluded buyers carry reasons (incompatible_crop, no_capacity,
  shelf_life_exhausted or nonpositive_net_revenue). Eligible buyers left
  unused after recovery are not exclusions.
- `combined_summary` includes harvest_kg, primary_allocated_kg,
  initial_surplus_kg, buyer_allocated_kg, final_unallocated_kg,
  combined_gross_revenue, combined_transport_cost, combined_net_revenue
  and confirmed_sales=false. The service checks that harvest equals primary
  allocation plus buyer allocation plus final unallocated kg in integer units.

### Harvest response field reference

HTTP 200 returns one object without a wrapper. It includes every top-level
key below, even for empty rankings. Numeric fields are finite JSON numbers.
Use kg, INR, km, hours and days as indicated by the field names. Keep full
precision until display. For balance checks in JavaScript sum integer units
using `Math.round(kg * 10000)` per shipment. Never add fixed to greedy.

- `status` is the primary status string from the result table above.
  `synthetic_data` is true and `warnings` is a string array.
  `harvest` echoes the five required fields and adds `crop_name` (string).
  `unallocated_kg` is the numeric primary balance. `surplus_input` has
  the same fields as `harvest` with `unallocated_kg` replacing `harvest_kg`.
- `market_inputs` maps each selected ID to an object with strings
  `market_id`, `market_name`, `district`, numeric `daily_capacity_kg`,
  `remaining_capacity_kg`, `demand_already_met_kg`, `existing_capacity_usage_kg`
  and nullable numbers `price_per_kg`, `arrivals_kg`, `predicted_demand_kg`,
  `remaining_demand_kg`. Missing estimates are null, never zero-filled.
  `source` is `historical_synthetic`, `user` or `unavailable`. `sample_count`
  is an integer. `fallback_level` is 1–5 and `scope` is respectively
  `crop_market_season`, `crop_market`, `crop_district_season`, `crop_district`
  or `crop`. Both are null without historical estimates. `sources` maps
  the four override names in the request example to their individual
  source strings, including `assumed_zero` for omitted commitments.
- `ranked_markets` is an ordered array of objects with strings `market_id`,
  `market_name`, `district`, `crop_id` and numbers `ranking_score`,
  `distance_km`, `average_speed_kmph`, `travel_time_hours`, `freshness_score`,
  `cost_per_kg_per_km`, `unit_transport_cost`, `price_per_kg`, `net_price_per_kg`,
  `demand_kg`, `capacity_kg`, `effective_capacity_kg`. Demand and capacity
  here are remaining amounts. `excluded_markets` is an array of objects
  with string `market_id`, string array `reasons` and either `missing`
  (string array of unavailable input names) or numeric `distance_km`,
  `travel_time_hours`, `net_price_per_kg`.
- `greedy` and `fixed` are objects with `strategy` (matching key string),
  numbers `harvest_kg`, `total_allocated_kg`, `unallocated_kg`,
  `total_gross_revenue`, `total_transport_cost`, `total_net_revenue`
  and `allocations` (array of objects with string `market_id`, `market_name`
  and numeric `allocated_kg`, `demand_kg`, `capacity_kg`, `gross_revenue`,
  `transport_cost`, `net_revenue`). Join routes by ID. `comparison` contains
  signed numbers `allocated_kg_diff`, `unallocated_surplus_diff`,
  `gross_revenue_diff`, `transport_cost_diff`, `net_revenue_diff`.
- `surplus` and `combined_summary` are objects with the fields listed in
  Additional result fields above. All scalar amounts, counts, percentages
  and scores are numbers. `status` and `spoilage_risk` are strings.
  `ranked_buyers` and `allocations` are ordered arrays of buyer objects.
  Identity fields `buyer_id`, `buyer_name`, `buyer_type`, `district` are
  strings. Other buyer fields are numeric. Ranked rows omit `allocated_kg`,
  `gross_revenue`, `transport_cost` and `net_revenue`. `excluded_buyers`
  contains identity objects with `reasons` (string array) and may include
  ranking metrics for shipments rejected after rounding.
- `surplus.assumptions` contains numeric `high_risk_days`, `medium_risk_days`,
  `limitations` (string array), `confirmed_sales` (false) and `transport`
  (null without surplus, otherwise an object with numeric `cost_per_kg_per_km`
  and `average_speed_kmph`, plus strings `cost_per_kg_per_km_source` and
  `average_speed_kmph_source`, both `market_profile_median` via HTTP).
  `combined_summary.confirmed_sales` is also false.

Example HTTP 200 excerpt for the README request with all markets:

```json
{
  "status": "partial",
  "synthetic_data": true,
  "combined_summary": {
    "harvest_kg": 300000, "primary_allocated_kg": 284806.7361,
    "initial_surplus_kg": 15193.2639, "buyer_allocated_kg": 15193.2639,
    "final_unallocated_kg": 0, "combined_gross_revenue": 9253418.1118,
    "combined_transport_cost": 595518.6387, "combined_net_revenue": 8657899.4731,
    "confirmed_sales": false
  }
}
```

Here `surplus.status` is `recovered`. Use `combined_summary.final_unallocated_kg`
to display the final balance even when the primary status is `partial`.
No eligible destinations or no earlier observations still return 200.
Failures return one string field `error`, e.g. `{"error":"Unknown crop_id."}`.
Handle 400 for malformed JSON or invalid inputs, 415 for non-JSON content,
503 for unusable required data or model (buyers only when surplus exists)
and 500 for unexpected failures. No recommendation is returned on errors.

## Local API

From the repository root run
`.\.venv\Scripts\python.exe -m flask --app backend.app run --port 5002`.
The base URL is http://127.0.0.1:5002. Local Vite origins on localhost
and 127.0.0.1 at port 5173 are allowed by CORS.

### GET /api/health

```json
{"status":"ok","project":"Farm2Market"}
```

### GET /api/crops

```json
[
  {"crop_id":"C001","crop_name":"Tomato","shelf_life_days":7},
  {"crop_id":"C002","crop_name":"Onion","shelf_life_days":30},
  {"crop_id":"C003","crop_name":"Potato","shelf_life_days":21}
]
```

### GET /api/markets and GET /api/markets?district=Kolar

Omit the filter to list all markets. Matching ignores case and surrounding
spaces. No matches return an empty array.

```json
[{"market_id":"M001","market_name":"Kolar Market 1","district":"Kolar","latitude":13.1,"longitude":78.1,"capacity_kg":1000}]
```

### GET /api/model/status

Returns HTTP 200 even if the model cannot be used. Status is one of
`missing`, `unloadable` or `available`. Only the last sets available to true.
The algorithm and synthetic flag describe the configured training pipeline.
The check loads the trusted local artifact and checks its prediction interface.
It does not train or assess accuracy. Never place untrusted Joblib files at
`ml/models/demand.joblib`.

```json
{"available":false,"status":"missing","algorithm":"RandomForestRegressor","synthetic_data":true}
```

### POST /api/predict

Send a single application/json object. Copy crop_name into crop and
market_name into market. Never include demand_kg. The API still requires
and validates price_per_kg for compatibility. Model B receives only the
other nine fields. Price is available in the form for future revenue
calculations. The prediction service does not persist it or calculate revenue.

```json
{
  "date":"2026-10-05", "month":10, "season":"Post-Monsoon",
  "crop_id":"C001", "crop":"Tomato", "district":"Kolar",
  "market_id":"M001", "market":"Kolar Market 1",
  "price_per_kg":20, "arrivals_kg":100
}
```

Successful responses have a numeric predicted_demand_kg and synthetic_data
set to true. This example shows the format only.

```json
{"predicted_demand_kg":52.5,"synthetic_data":true}
```

### Errors

Invalid fields or malformed JSON return 400. Unsupported media types return
415. Unavailable or invalid catalogues and missing or unloadable models return
503 on dependent endpoints. Unexpected failures return 500. Example 503 body:

```json
{"error":"Demand model is missing."}
```
