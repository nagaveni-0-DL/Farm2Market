# Farm2Market — Phase 1 demand prediction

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

Use an actual market label from the dataset in place of this illustrative
name. The prediction input omits the training target.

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

## Pending work and dependencies

- Use one shared crop and market lookup across all five files. The four
  other schemas and canonical market names are pending in this workspace.
  Confirm schema and date coverage when it arrives.
- The ML team can then run `.\.venv\Scripts\python.exe -m ml.train_model`.
  Review the synthetic holdout metrics and keep `ml/models/demand.joblib`
  local. No final model or real-world accuracy estimate exists.
- API integration is outside Phase 1. Allocation and surplus management
  remain unchanged.
