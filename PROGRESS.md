# Farm2Market progress

## Current status

Implementation through Phase 8C is complete in the working tree. Phase 9
covers verification, repository hygiene and documentation. See the
[setup guide](README.md#installation) for current instructions and
[GitHub submission steps](#github-submission-steps) for outstanding work.
Earlier sections record the behavior and test counts at each milestone.

## Phase 1 — Demand prediction

### Completed

- Added schema validation, calendar features and one-hot encoding.
- Implemented Random Forest training, synthetic holdout metrics and Joblib
  persistence of the entire preprocessing and regression pipeline.
- Added single-record inference in kilograms and temporary fixture tests.

### Technical decisions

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

### Example prediction input

The prediction input uses the agreed market name and omits the training target.

```json
{
  "date": "2026-01-15", "month": 1, "season": "Winter",
  "crop_id": "C001", "crop": "Tomato",
  "market_id": "M001", "district": "Kolar", "market": "Kolar Market 1",
  "price_per_kg": 25.5, "arrivals_kg": 1500
}
```

### Test results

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

### Finalized Phase 2 data contract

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
- Phase 2 specified the transport and buyer schemas. Phase 4A verified
  record counts and cross-file references against the submitted datasets.

## Phase 3 — React dashboard

- App provides responsive hash navigation and a status refresh button.
  Overview shows connectivity, crop and market catalogue availability and
  model status.
- Workspace uses shared Field and Choice controls. Harvest planner stores
  one saved harvest in sessionStorage for the current browser tab. Clear
  harvest removes it. Saving again replaces it. No allocation request is sent.
- Demand forecast uses catalogue names and IDs and derives month and season
  from the selected date. Only the ten forecast fields go to POST /api/predict.
  Farm coordinates, harvest quantity and the target stay out of the payload.
  Estimates require a successful synthetic response.
- Phase 3 introduced About and placeholders for allocation, transport,
  surplus and alternative buyers. Phase 8 connected these views to analysis results.
- The central API service reads VITE_API_BASE_URL with a default of
  http://127.0.0.1:5002. It uses GET /api/health, /api/crops, /api/markets
  and /api/model/status. See frontend/.env.example for overrides.
- Installed lucide-react 1.94.0, @fontsource-variable/manrope 5.3.2 and
  development-only playwright-core 1.66.1 in frontend.

### Verification

- All 61 backend and ML tests passed in 5.65 seconds.
- Frontend lint, three Node tests and the Vite production build passed.
- After building, npm.cmd run test:browser used installed Chrome and a
  local preview on port 4173. All eight views passed navigation and overflow
  checks at 320, 390, 820 and 1366 pixels. Checks covered offline and missing
  resources, planner validation and persistence, exact prediction fields,
  a successful synthetic estimate and HTTP 400, 415, 503 and 500.
  Responses were intercepted in an isolated test browser. Phase 4B added
  live verification with the trained model.

## Phase 4A — Dataset integration

Moved the five datasets, generate_dataset.py and validate_dataset.py from
backend/data/ to data/. Both scripts locate sibling files using __file__.
Merged the dataset notes into [data/README.md](data/README.md). Removed
the unused backend/scripts/generate_demand.py after checking references.
Only data/generate_dataset.py is canonical. No datasets were regenerated.

### SHA-256 verification

Each digest below was measured on the working files before and after relocation.

| File | SHA-256 before and after | Comparison |
| --- | --- | --- |
| synthetic_demand.csv | `E425D95C59B975E58E4980F1EB021C28B354EB0F8533025F9366BDACAC0C6668` | Match |
| transport.json | `CE4B26CB44CD71FAC8EFD7A85C3EA77B98DF961E2509B1EC894436B7DA6031DA` | Match |
| buyers.json | `265894D3E938FC90D694BD98736E67EEBF90B3BA1A5000DCFE9CF587024B9AF2` | Match |
| crops.json | `96863D3E6758CD59BF5EFD4EEEE825A35C1A61205B7E01F36D2DC0E7A12D7787` | Match |
| markets.json | `622938942BCE7A0ADA675F3C88D46FF76B3B33CB89954B010ED3D3428AEFC656` | Match |

### Integration checks

- The root validator passed 55,719 checks with zero issues. The five counts
  were 5,000 demand rows, 3 crops, 50 markets, 50 transport records and 25 buyers.
- ML preprocessing accepted all 5,000 rows and 11 columns. The date split
  yields 3,976 training rows through May 24, 2025 and 1,024 holdout rows
  starting May 25. No production training was performed.
- Flask's test client used the default data directory. GET /api/crops,
  /api/markets and /api/markets?district=Kolar returned 200 with 3, 50 and
  10 records respectively. GET /api/model/status returned 200, missing,
  available=false, RandomForestRegressor, synthetic_data=true.
- Added tests/test_dataset_integration.py to guard default paths, filtering
  and CSV-to-catalogue agreement. All 62 Python tests passed in 6.28 seconds.
  Frontend lint, all 3 unit tests and the production build passed (2.05 seconds).

### Limitations and Phase 4B

Generated price depends on a shortage calculated from the target, creating
potential leakage. Expected price and arrivals are user-provided assumptions
at inference time. Demand follows simplified crop, district and seasonal
multipliers with fresh random variation per row and no persistent individual
market effects. There is no real-world validation. Five market-days exceed
daily capacity for aggregate arrivals and one for aggregate demand. See the
dataset notes for details. These findings were preserved without altering data.

## Phase 4B — Synthetic demand model comparison

The unchanged dataset was split once by date. Training used 3,976 rows
through 2025-05-24. Testing used 1,024 later rows. Both pipelines fitted
one-hot encoders only on training rows and used the same 100-tree Random
Forest settings (seed 42, squared error, bootstrap, all features, unlimited
depth). There was no tuning on the test period.

| Estimator | Fit seconds | Train MAE / RMSE (kg) | Train R² | Test MAE / RMSE (kg) | Test R² |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training mean 6,407.33 kg | — | 1,176.51 / 1,463.06 | 0.0000 | 1,203.03 / 1,515.16 | −0.0193 |
| A with price | 24.27 | 347.00 / 435.68 | 0.9113 | 950.84 / 1,184.30 | 0.3773 |
| B without price | 20.33 | 357.90 / 449.01 | 0.9058 | 971.49 / 1,211.83 | 0.3480 |

Selected B in advance because demand influences simulated price. The
20.65 kg difference in test MAE does not prove how much gain is leakage.
Price accounted for 14.18% of A's impurity importance. Arrivals (16.05%)
and district (14.50%) led B. B's 90th percentile absolute error was
2,031.19 kg. The large generalization gap and simplified simulation limit
use to synthetic demonstrations. No real-world accuracy has been established.

From the repository root, reproduce the ignored local pipeline at
`ml/models/demand.joblib` and the [evaluation report](reports/demand/README.md)
with the following commands.

```powershell
.\.venv\Scripts\python.exe -m ml.train_model
.\.venv\Scripts\python.exe -m ml.plots
```

The API validates all ten original fields. Model B receives nine, excluding
price. Harvest analysis uses price for revenue estimates.
Flask returned 200 and available=true. Chrome loaded 3 crops and 50 markets,
showed Ready, and rendered a synthetic 5,956.377 kg estimate for C001 at
M001 on 2026-10-05 with arrivals of 7,200 kg at both ₹30 and ₹50 per kg.
The Flask test client returned 8,075.681 kg for C002 at M011 on 2026-07-15
with arrivals of 8,000 kg and ₹34/kg.

All 65 Python tests, frontend lint, 3 Node tests, Vite build, isolated
browser checks and live integration passed. See [current verification instructions](README.md#verify-the-setup).

## Phase 5A — Market allocation review

Reviewed the merged feature/market-allocation contribution at a8e2710.
The original implementation and tests were preserved. See the
[interface review, measured scenarios and proposed API](docs/allocation_review.md).

- The package exports Haversine distance, travel time, transport cost,
  freshness and revenue helpers. rank_markets accepts farm coordinates,
  crop ID, market rows, transport profiles, demand records, crop information
  and optional weights. It returns a sorted list. The default score uses
  40% normalized nonnegative net price/kg, 25% normalized demand, 20%
  freshness and 15% normalized capacity. Distance is straight-line km.
- allocate_harvest_greedy takes harvest kg and ranked rows, capping each
  shipment by remaining harvest, supplied demand and capacity. The optional
  skip_unprofitable flag defaults to false. allocate_harvest_fixed accepts
  normalized shares or splits equally. Both return per-market shipments,
  gross, freight, net and remaining kg. compare_allocations returns both
  summaries and greedy-minus-fixed differences. Greedy is a heuristic.
- Root validator passed 55,719 checks. All three crops ranked across 50
  markets with numeric JSON and historical CSV strings. The ranker averages
  supplied rows across dates. Historical averages must not be used as live data.
- The test adapter used the existing Model B via predict_demand for three
  candidates, with user-scenario prices and arrivals. Price affects revenue
  only, not prediction. A 10,000 kg harvest was fully split across Bengaluru
  and Kolar. A 30,000 kg harvest left 12,334.4285 kg. Simulated free capacity
  of 100 kg per market left 700 kg of 1,000. These are synthetic scenarios.
- All 20 teammate tests passed. The final suite had 96 passed, 2 strict
  expected failures and no skips in 17.25 seconds. Eleven new checks passed.
  Independent rounding can overallocate in both strategies. A 2 kg equal
  split reported 2.0001 kg. The deployed model checksum was unchanged.
- The review identified remaining-demand accounting, shared capacity,
  expiry, precision and the surplus handoff as integration tasks. Phase 5B
  addressed them and Phase 7 exposed the unified endpoint.

## Phase 5B — Backend harvest analysis

Implemented [analyze_harvest](backend/services/harvest_service.py) as a Python
service. See the [contract](docs/data_contract.md#harvest-analysis-service)
and [measured comparison](docs/allocation_review.md#phase-5b-implementation).
No HTTP endpoint or frontend changes. No reservations or buyer matching.

- Integer 0.0001 kg units replace row rounding. Reject excess harvest
  precision, floor remaining limits, distribute fixed target remainders by
  largest fraction then ascending market ID. Capped shares stay unallocated.
  Both prior expected failures now pass.
- The transport loader validates unique references, coverage, speeds and
  rates. Historical synthetic prices and arrivals use medians strictly before
  the date, within crop by market/season, market, district/season, district,
  then all markets. Record scope, count, level and field overrides. Missing
  estimates exclude a market. Resource failures remain distinct.
- Load Model B once and predict in a batch without price. Subtract only
  explicit demand met and daily capacity usage, never expected arrivals.
  Missing commitments default to zero with disclosure. Exclude exhausted
  limits, travel at least as long as remaining life and nonpositive net
  price before normalization. Preserve 40/25/20/15 profitability, demand,
  freshness and capacity weights. Greedy and fixed share eligible limits.
- All 50 markets qualified for the 2026-10-05 Kolar Tomato simulation.
  For 10,000 kg, greedy net after transport was INR 324,429.1853 versus
  INR 273,327.3430 fixed. For 300,000 kg the respective balances were
  15,193.2639 and 22,481.4161 kg. The handoff carries the greedy balance,
  crop ID/name, date, farm and remaining shelf life.
- Full suite passed 125 tests in 9.66 seconds with zero skips or expected
  failures. Dataset and deployed model SHA-256 values remained unchanged.
  Synthetic estimates are not live availability. Haversine travel and cost
  estimates are simplified. Weighted greedy ranking has no optimality guarantee.

## Phase 6 — Surplus and alternative buyers

The Python harvest service now passes only the original greedy balance to
`analyze_surplus`. Primary results, handoff and fixed comparison are preserved.
See the [contract](docs/data_contract.md#surplus-and-alternative-buyers) for
configuration and response fields. No new route, frontend or booking action.

- Configurable simulated risk is none for no surplus, expired at zero days,
  high through day 1, medium through day 3 and low thereafter.
- The catalogue reader validates buyer identity, accepted crops, types,
  districts, coordinates, prices and capacity for all 25 synthetic buyers.
  There are no buyer transport profiles. The configurable defaults use
  market profile medians of 0.0271 INR/kg/km and 35.5 km/h.
- Exclude incompatible crops, exhausted capacity, transit at least as long
  as remaining life and nonpositive returns. Sort by highest unit net, then
  highest freshness, shortest distance and ascending buyer ID. Greedily cap
  each shipment at available surplus and floored daily capacity in 0.0001 kg
  units. Each recommendation assumes full buyer capacity and direct travel.
  No verified orders, buyer freight rates or road routes are available.
- The combined summary adds primary greedy and buyer revenue and freight
  once. Zero surplus skips buyer matching. Percentages use harvest for the
  initial surplus and initial surplus for recovery.

### Verified scenarios

Model B, all 50 markets, C001 Tomato, 2026-10-05, Kolar farm at
13.1367, 78.1292, three days remaining. No overrides or declared commitments.
Values below are synthetic recommendations. Amounts are INR and weights kg.

| Harvest | Primary | Initial surplus | Buyers | Final balance | Combined gross | Freight | Combined net |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10,000 | 10,000 | 0 | 0 | 0 | 331,390.5380 | 6,961.3527 | 324,429.1853 |
| 300,000 | 284,806.7361 | 15,193.2639 | 15,193.2639 | 0 | 9,253,418.1118 | 595,518.6387 | 8,657,899.4731 |
| 400,000 | 284,806.7361 | 115,193.2639 | 85,000 | 30,193.2639 | 12,064,671.2015 | 712,663.4888 | 11,352,007.7127 |

The middle case used B008, B003 and B019, recovering 100% of surplus and
838,669.5845 INR net after buyer freight. The largest case exhausted all
15 eligible buyers, recovering 73.7890% and 3,532,777.8241 INR net.
All three balances reconciled exactly. Model B and all five dataset SHA-256
values were unchanged. The complete Python suite passed 161 tests in 8.79 s
(125 prior and 36 new, zero skipped).

## Phase 7 — Unified harvest analysis API

Added [POST /api/analyze-harvest](docs/data_contract.md#harvest-analysis-service)
through a dedicated Flask blueprint. It uses the application's data and model
paths, existing validation, Model B, market and buyer services and conservation
checks. The response includes all ranked buyers even when only a subset was
allocated. Primary and final balances remain separate. Non-finite results
cannot be serialized. CORS and prior routes are unchanged.

The complete Python suite passed 196 tests in 10.03 s (161 existing, 35 new,
zero skipped). Coverage includes overrides, invalid input, missing or invalid
resources, sanitized errors, existing routes, CORS, shipment totals and revenue.

Live HTTP checks used the Phase 6 C001 Kolar farm (13.1367, 78.1292),
2026-10-05, three days left and all markets with automatic inputs.
Every parsed response equalled the full direct service result. Final-run
local round trips include reading the body and are individual observations.

| Harvest kg | HTTP | ms | Primary kg | Buyer kg | Final kg | Combined net INR |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10000 | 200 | 701.22 | 10000 | 0 | 0 | 324429.1853 |
| 300000 | 200 | 267.79 | 284806.7361 | 15193.2639 | 0 | 8657899.4731 |
| 400000 | 200 | 273.18 | 284806.7361 | 85000 | 30193.2639 | 11352007.7127 |

These are synthetic recommendations. Prices, route estimates and buyer
availability are unconfirmed. Freight is the only deducted cost.

## Phase 8 — React dashboard integration

Connected the planner to the unified API. Shared in-memory results now
drive Overview, Market allocation, Transportation analysis, Surplus
management and Alternative buyers. Edits invalidate results. Draft saving
remains separate. Joined shipments by ID and excluded zero-quantity rows
from delivery counts. Model performance imports the evaluation JSON and
four SVGs during the build. No new dependencies or backend changes.

See [startup, screenshots and live results](docs/dashboard.md). All 196
backend/ML tests passed in 9.85 s. Frontend lint, seven unit tests, the
production build and both Chrome suites passed. Isolated checks covered
offline services, unavailable resources, invalid inputs, pending requests,
duplicate prevention and retry. Live checks covered stale result removal,
forecast regression, all nine views at 1366, 820, 390 and 320 pixels,
and decoding the four evaluation plots.

The three Phase 7 scenarios reproduced the same quantities and financial
totals in React. Recovery was inapplicable, 100% and 73.789% respectively.
An expired 10000 kg harvest had no eligible markets or buyers and zero
revenue.

## Phase 8B — Bilingual farmer dashboard

Sell my crops suggests shelf life and supports district approximations,
click-to-locate and advanced coordinates. The header remembers English or
ಕನ್ನಡ locally. Both interfaces send canonical English identifiers. The
summary, destination cards and leftover risk messages use the existing
API results. Technical Insights retains the model evaluation in English.

All 196 backend and ML tests and 8 frontend unit tests passed. Lint, the
production build, isolated Chrome checks and live Flask checks passed.
Both languages were checked across nine views at 1366, 820, 390 and 320 px.
Chrome used an emulated location grant and simulated denial, timeout and
unavailable errors. Physical GPS and screen readers remain untested.
Kannada labels, risk descriptions and financial wording need native-speaker
review. Rendering depends on installed Kannada fonts.

[English summary](docs/screenshots/8b-overview-en.png) ·
[ಕನ್ನಡ summary](docs/screenshots/8b-overview-kn.png) ·
[Location sources, test results and gallery](docs/dashboard.md)

## Phase 8C — Dashboard design

The header marks the active language with a check. Crop choices are text-only.
The summary separates crop weights from money and shows each destination
group’s share of the harvest. Leftover percentages use the amount left after
market allocation. Market and buyer cards emphasize suggested quantities
and earnings after delivery. Technical Insights retains the saved evaluation
and links to full-size charts.

All 196 backend and ML tests and 8 frontend tests passed. Lint, the production
build and both Chrome suites passed. The live suite compared four harvests
with the Phase 8B quantities and financial totals, then replayed each request
and compared the complete JSON responses. All four matched.

Both languages passed the nine-view layout checks at 1366, 820, 390 and
320 px. Keyboard checks covered crop selection, focus, location disclosure,
language selection and closing the mobile menu. Selected contrast pairs
were measured. Physical GPS, screen readers and native-language review
remain outstanding. [Phase 8C gallery](docs/dashboard.md#phase-8c-screenshots)

## Phase 9A — Repository audit

The audit verified the published main and teammate branch tips were
ancestors of the feature branch at the time of inspection. It checked
dependency versions, startup, saved holdout metrics and the tracked inputs
for model reproduction. Both Chrome suites passed, including four live
harvest regressions with identical JSON on replay. The audit identified
missing ignore rules, incomplete onboarding guidance and untracked
dashboard files that need to be included in the submission.

## Phase 9B — Repository hygiene and documentation

Kept the application and datasets unchanged. Extended ignore coverage for
local environment variants, keys, credentials, browser output and temporary
files while retaining environment examples. Updated the root and
[frontend guides](frontend/README.md) with setup, training, configuration
and testing instructions.

| Verification | Result |
| --- | --- |
| Backend and ML suite | 196 passed |
| Dataset validator | 55,719 checks, zero issues |
| Frontend unit tests | 8 passed |
| Oxlint and production build | Passed |
| Git ignore rules | 32 protected paths ignored, 147 eligible paths retained |
| Documentation | 123 local references resolved, including all 48 screenshots |

The browser results above belong to the Phase 9A audit. This cleanup did
not retrain the deployed pipeline or regenerate the datasets. A separate
clean installation, Linux and macOS execution, physical GPS, screen readers
and native Kannada review remain unverified. Independent data is necessary
to assess real-world demand, delivery times and buyer availability.

## GitHub submission steps

- [ ] Review and stage the full intended change set, including new source
  files, tests, documentation and all referenced screenshots.
- [ ] Inspect the staged diff and run `git diff --cached --check`. Confirm
  that local configuration, dependencies, builds and trained models are absent.
- [ ] Commit and push `feature/ml-backend` after approval.
- [ ] Verify the published branch on a clean checkout using the
  [installation](README.md#installation) and [test](README.md#verify-the-setup)
  instructions.
- [ ] Open a pull request into `main`, review the diff and checks, and
  merge only after approval.
