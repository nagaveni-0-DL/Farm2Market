# Farm2Market progress

## Phase 1 — Demand prediction

## Completed

- Added schema validation, calendar features and one-hot encoding.
- Implemented Random Forest training, synthetic holdout metrics and Joblib
  persistence of the entire preprocessing and regression pipeline.
- Added single-record inference in kilograms and temporary fixture tests.

## Technical decisions

- Require string IDs. C001, C002 and C003 correspond to Tomato, Onion and
  Potato. Validate M001–M050 in groups of ten against Kolar, Bengaluru,
  Mysuru, Tumakuru and Chikkaballapur respectively.
- Use YYYY-MM-DD dates and matching numeric months. Reject duplicate
  (date, crop_id, market_id) keys even when measurements differ.
- Confirmed season calendar in ml/preprocessing.py for all generated data:
  Winter (Dec–Feb), Summer (Mar–May), Monsoon (Jun–Sep), Post-Monsoon
  (Oct–Nov). Use these exact labels in CSVs, including the hyphen.
  The ML validator normalizes capitalization before encoding.
- Split sorted distinct dates 80/20, rounding the test date count up.
  Row proportions can differ when dates have different record counts.
- Fit on training rows only. Exclude demand and unrelated columns. Treat
  price and arrivals as known at prediction time. Ignore unseen categories
  during encoding. Use random_state=42 for repeatable training.
- Report MAE and RMSE in kg and R² without units. R² is undefined when
  the holdout has no variation. Results describe synthetic data only.

## Example prediction input

The prediction input uses the agreed market name and omits the training target.

```json
{
  "date": "2026-01-15", "month": 1, "season": "Winter",
  "crop_id": "C001", "crop": "Tomato",
  "market_id": "M001", "district": "Kolar", "market": "Kolar Market 1",
  "price_per_kg": 25.5, "arrivals_kg": 1500
}
```

## Test results

On 2026-12-19 the full suite passed with 32 tests and no warnings
(31 ML cases and the existing Flask health test). Tests used in-memory
records and a temporary Joblib file. They verify behavior, not accuracy.
Coverage includes all 50 market IDs, all months, changed measurements on
duplicate keys, exclusion of target copies and training-only encoding.
Git ignores Joblib files inside and outside ml/models.

From the repository root in PowerShell, run
`.\.venv\Scripts\python.exe -I -m pytest -o pythonpath=. -q tests`.

## Phase 2 — Flask REST API

- Preserved GET /api/health. Added GET /api/crops and GET /api/markets
  with an optional district filter for markets.
- Added GET /api/model/status and POST /api/predict. The shared loader
  distinguishes missing and unreadable models. No automatic training or
  fallback prediction occurs.
- Separated Blueprint routes from services, reused ML validation and
  restricted CORS to local Vite origins on port 5173.
- See [the data contract](docs/data_contract.md) for example requests,
  responses and finalized catalogue requirements.
- Final compatibility review passed all 61 tests in 4.38 seconds with no
  warnings (32 existing health and ML tests plus 29 API cases).
  Temporary catalogues and a temporary fitted pipeline were used.
  Flask listed all five API routes.

Run from the repository root in PowerShell, using separate terminals.

```powershell
.\.venv\Scripts\python.exe -m flask --app backend.app run
.\.venv\Scripts\python.exe -I -m pytest -o pythonpath=. -q tests
```

## Finalized Phase 2 data contract

- All four JSON files contain top-level arrays of objects. The crop API
  verifies C001 Tomato (7 days), C002 Onion (30 days) and C003 Potato
  (21 days). Three regression cases reject mismatched shelf lives.
- `transport.json` has 50 records with `market_id`, `cost_per_kg_per_km`
  and `average_speed_kmph`.
- `buyers.json` has 25 records with `buyer_id`, `buyer_name`, `buyer_type`,
  `district`, `latitude`, `longitude`, `accepted_crop_ids`, `capacity_kg`
  and `price_per_kg`. Allowed types are Restaurant, Wholesaler and
  Processing Unit.
- Capacities are daily limits in kilograms. Prices are INR per kilogram.
  Transport rates are INR per kilogram per kilometre.
- Phase 2 does not consume transport or buyer records. Their counts and
  cross-file references remain to be checked when the datasets arrive.

## Pending work and dependencies

- Await the five final datasets and verify actual catalogue and CSV consistency.
- The ML team can then run `.\.venv\Scripts\python.exe -m ml.train_model`.
  Review the synthetic holdout metrics and keep `ml/models/demand.joblib`
  local. No final model or real-world accuracy estimate exists.
- Frontend integration, allocation and surplus management remain separate.
