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
