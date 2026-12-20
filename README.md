# Farm2Market

Farmers deciding where to sell perishable crops face a trade-off. A high
price at a distant market can be offset by delivery costs, and a market may
only have room for part of the harvest. Unsold produce loses freshness
while the farmer looks for another buyer.

Farm2Market is a bilingual harvest planning demonstration for five districts
in Karnataka. It uses **synthetic data** to help farmers compare destinations,
estimate earnings after delivery and find potential outlets for leftover
crops. It does not place orders or reserve capacity.

[Install](#installation) · [Run locally](#run-locally) · [Tests](#verify-the-setup) ·
[How recommendations work](#how-recommendations-work) · [Screenshots](docs/dashboard.md#phase-8c-screenshots)

## Objectives and features

- Estimate demand by crop, market and date, then compare fixed and ranked
  allocations under capacity, freshness and delivery constraints.
- Show the quantity to send, expected price per kg, gross income, delivery
  costs and remaining earnings for each recommended destination.
- Flag spoilage risk and suggest simulated restaurants, wholesalers and
  processing units for any balance left after market allocation.
- Make the plan understandable in English and Kannada while keeping model
  evaluation, ranking details and assumptions available for academic review.

## Phase 8C — Dashboard design

The header marks the active language with a check. Crop choices are text-only.
The summary separates crop weights from money and shows each destination
group’s share of the harvest. Leftover percentages use the amount left after
market allocation. Market and buyer cards emphasize suggested quantities
and earnings after delivery. Technical Insights retains the saved evaluation
and links to full-size charts.

[English summary](docs/screenshots/8c-overview-en.png) ·
[ಕನ್ನಡ summary](docs/screenshots/8c-overview-kn.png) ·
[Full gallery and checks](docs/dashboard.md#phase-8c-screenshots)

## Planning a sale

Switch between **English** and **ಕನ್ನಡ** in the header. The browser remembers
the language in localStorage. Open **Sell my crops**, choose a crop, enter
kilograms and the harvest date, and adjust the suggested days of freshness.
Select a district for an approximate location, or click **Use my current
location** and confirm your district. **Advanced Location Settings** accepts
coordinates. **Save draft** keeps a validated plan including location in this
tab. **Clear harvest** removes it.

**Find places to sell** sends the location to the displayed API for delivery
estimates. Check the server address before submitting. **Harvest summary**
shows the suggested split and income after delivery. Growing and other costs
are excluded. These simulated suggestions confirm no sales. Editing the plan
clears results. Reloading restores only the saved draft. **Technical Insights**
and expandable technical tables retain English model and allocation details.

[English planner](docs/screenshots/8c-planner.png) · [ಕನ್ನಡ planner](docs/screenshots/8c-planner-kn.png) ·
[Results, reference coordinates and screenshots](docs/dashboard.md)

The device location button requests browser permission only when pressed.
Select the district separately. No reverse geocoder is used. Device location
requires a secure context such as localhost or HTTPS. If permission is denied,
use the district reference point or enter coordinates. District points are
approximate and may differ substantially from the actual farm. Drafts include
the location, so clear them on shared devices.

## Architecture and technology

```text
React dashboard → Flask REST API → catalogue and harvest services
                                     ├─ historical estimates from data/
                                     ├─ saved scikit-learn pipeline → forecast in kg
                                     ├─ market ranking → fixed and greedy allocations
                                     └─ greedy balance → buyer matching → combined summary

reports/demand/ → Vite build → Technical Insights
```

The browser sends JSON to `POST /api/predict` for a single forecast or
`POST /api/analyze-harvest` for a complete plan. Flask also serves health,
model status and catalogues. See the [HTTP contract](docs/data_contract.md).
Data comes from local CSV and JSON files. No database or third-party map
service is required.

| Layer | Tools |
| --- | --- |
| Dashboard | React 19, React DOM, JavaScript/JSX, CSS, Vite 8, Lucide React, Manrope and system Kannada fonts |
| Browser APIs | Fetch, Geolocation, localStorage and sessionStorage |
| Backend | Python 3.13, Flask, Flask-CORS |
| Training and inference | pandas, NumPy, scikit-learn, SciPy and Joblib |
| Development and verification | Git, GitHub, pip, Node.js, npm, pytest, Node test runner, Oxlint, Playwright Core and installed Chrome |

## Repository layout

| Path | Purpose |
| --- | --- |
| [backend/](backend/) | Flask routes, services, allocation algorithms and pinned Python requirements |
| [frontend/](frontend/) | React application, Vite configuration and browser checks |
| [data/](data/README.md) | Synthetic CSV and JSON files, generator and validator |
| [ml/](ml/) | Preprocessing, training, inference, evaluation and plotting |
| [ml/models/](ml/models/) | Local trained pipeline, ignored except for the directory placeholder |
| [reports/demand/](reports/demand/README.md) | Tracked evaluation metrics, holdout predictions, importances and charts |
| [tests/](tests/) | Backend, ML, integration and dataset tests |
| [docs/](docs/) | API contract, allocation review and dashboard gallery |
| [PROGRESS.md](PROGRESS.md) | Implementation history, verification and submission status |

## Installation

Use Git, Python **3.13** with pip and venv, and Node.js with npm. The locked
Vite version requires Node.js `^20.19.0 || >=22.12.0`. The verified Windows
environment used Python 3.13.7, Node.js 26.13.0 and npm 11.20.0.
Install Google Chrome for the browser suites. The shell examples below
start at the repository root after cloning.

### Clone the repository

```sh
git clone https://github.com/nagaveni-0-DL/Farm2Market.git
cd Farm2Market
```

Before the feature is merged, use `git switch feature/ml-backend` to work
with the published feature branch. A clone includes only committed and
pushed changes. After the merge, use the updated `main` branch.

### Windows PowerShell

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
Set-Location frontend
npm.cmd ci
Set-Location ..
```

### Linux and macOS

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
(cd frontend && npm ci)
```

These commands use the virtual environment directly. Activation is optional.
The Linux and macOS examples are provided for portability and have not been
tested on those platforms in this release.

### Environment configuration

The default API address is `http://127.0.0.1:5002`. No environment file is
needed for the default setup. To change it, copy the template once from the
repository root, then edit `VITE_API_BASE_URL` in `frontend/.env.local`.

| Shell | Command |
| --- | --- |
| PowerShell | `Copy-Item frontend/.env.example frontend/.env.local` |
| Linux or macOS | `cp frontend/.env.example frontend/.env.local` |

Use the server origin without `/api`. Restart Vite after changes and rebuild
for production. Vite exposes `VITE_*` values to the browser. Never put
credentials in them. Flask permits browser requests from localhost and
127.0.0.1 on port 5173. See [frontend setup](frontend/README.md).

## Reproduce the demand model

**A fresh checkout must generate `ml/models/demand.joblib`.** Git ignores
the trained pipeline. The API does not train automatically. The dashboard
can display saved charts without a model, but live demand and harvest
estimates require it.

Training fits both forests, saves Model B and rewrites tracked evaluation
files under `reports/demand/`. Training durations depend on the machine and
can change Git diffs even when the predictions agree. The second command
redraws the SVGs without fitting another model. Review report changes before
staging. Use the supplied datasets as they are.

**PowerShell**

```powershell
.\.venv\Scripts\python.exe -m ml.train_model
.\.venv\Scripts\python.exe -m ml.plots
```

**Linux and macOS**

```sh
.venv/bin/python -m ml.train_model
.venv/bin/python -m ml.plots
```

## Run locally

Open two terminals at the repository root. Leave the first server running
while starting the second.

| Terminal | Windows PowerShell | Linux and macOS |
| --- | --- | --- |
| 1 · Flask | `.\.venv\Scripts\python.exe -m flask --app backend.app run --port 5002` | `.venv/bin/python -m flask --app backend.app run --port 5002` |
| 2 · React | `Set-Location frontend` then `npm.cmd run dev -- --port 5173 --strictPort` | `cd frontend && npm run dev -- --port 5173 --strictPort` |

Check [health](http://127.0.0.1:5002/api/health) for `"status":"ok"` and
[model status](http://127.0.0.1:5002/api/model/status) for `"available":true`.
Open [the dashboard](http://localhost:5173) and check **Harvest summary**.
If the model is unavailable, check the training step and refresh service
status. If a route returns 404, confirm the process on port 5002 is running
this checkout.

## Simulate harvest and surplus allocation

With the saved Model B present and Flask running as described above, try
this request in PowerShell. The example uses explicit coordinates for
reproducibility.

```powershell
$body = @{
    crop_id = "C001"
    harvest_kg = 300000
    harvest_date = "2026-10-05"
    remaining_shelf_life_days = 3
    farm = @{ district = "Kolar"; latitude = 13.1367; longitude = 78.1292 }
} | ConvertTo-Json
$result = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5002/api/analyze-harvest" -ContentType "application/json" -Body $body
$result.combined_summary
$result.surplus.ranked_buyers
```

See the [HTTP contract](docs/data_contract.md#harvest-analysis-service)
for optional market inputs, response fields and errors. For direct Python
use, run the following from the repository root.

```python
from backend.services.harvest_service import analyze_harvest

result = analyze_harvest({
    "crop_id": "C001", "harvest_date": "2026-10-05", "harvest_kg": 300000,
    "remaining_shelf_life_days": 3,
    "farm": {"district": "Kolar", "latitude": 13.1367, "longitude": 78.1292},
})
print(result["combined_summary"])
print(result["surplus"]["allocations"])
```

The original `unallocated_kg` is the balance after primary markets.
Use `combined_summary.final_unallocated_kg` for the balance after buyer
recommendations. These are synthetic estimates without confirmed sales or
reservations. See the [simulation contract](docs/data_contract.md#surplus-and-alternative-buyers).

## Data and model evaluation

The [synthetic dataset](data/README.md) contains 5,000 demand observations
from 2023–2025, 50 markets, 50 transport profiles, 25 buyers and three crops
(Tomato, Onion and Potato). The five districts are Kolar, Bengaluru, Mysuru,
Tumakuru and Chikkaballapur. Missing observations do not imply zero demand.

**Random Forest Regression** uses one-hot encoding fitted on training data
and 100 trees per model with seed 42. A chronological split holds out the
latest 20% of distinct dates, rounded up. Training covers 3,976 rows through
24 May 2025. Testing covers 1,024 later rows from 25 May to 31 December 2025.

| Holdout estimator | MAE (kg) | RMSE (kg) | R² |
| --- | ---: | ---: | ---: |
| Training mean | 1,203.03 | 1,515.16 | −0.0193 |
| A with price | 950.84 | 1,184.30 | 0.3773 |
| B without price, deployed | 971.49 | 1,211.83 | 0.3480 |

Model A has lower test error, but synthetic prices incorporate a shortage
term derived from demand. Model B excludes price to reduce leakage and
lowers MAE by 19.25% relative to the mean baseline. Price remains part of
the forecast API contract and is used for harvest revenue. R² measures fit
relative to predicting the test mean. It is not percentage accuracy.
See the [evaluation report](reports/demand/README.md) for the error
distribution, feature importance and training–test gap.

## How recommendations work

1. **Historical medians.** Estimate price and arrivals using observations
   strictly earlier than the analysis date. Try crop, market and season,
   then crop and market, crop and district and season, crop and district,
   and finally the crop alone. API overrides can supply individual inputs.
2. **Demand and delivery.** Model B predicts kg per market. Deduct demand
   already met and capacity already used from their respective limits.
   Missing commitments default to zero. Haversine distance estimates
   straight-line surface kilometres. Travel time uses assumed speed and
   freight equals kg × km × the rate per kg per km.
3. **Weighted market ranking.** Exclude exhausted demand or capacity,
   journeys that use up the remaining shelf life and nonpositive earnings
   per kg after freight. Normalize earnings, demand and capacity across
   eligible markets and combine them with the freshness score.
4. **Fixed allocation** divides the harvest equally in the API comparison,
   caps each share at remaining demand and capacity, and leaves excess
   unassigned. **Greedy allocation** fills higher-ranked markets first,
   respecting the same limits. Only the greedy balance goes to buyers.
5. **Rule-based surplus classification.** No surplus means no risk rating.
   For leftovers, zero remaining days means expired, up to one day means
   high risk, over one through three days means medium risk and more than
   three days means low risk under the default rules.
6. **Alternative buyer matching.** Filter by accepted crop, available
   capacity, freshness on arrival and positive earnings after transport.
   Rank by net price per kg, then freshness, shorter distance and buyer ID.
   Allocate up to each buyer’s capacity and report the final unsold balance.

| Market ranking criterion | Weight |
| --- | ---: |
| Earnings after transportation per kg | 40% |
| Remaining demand | 25% |
| Freshness | 20% |
| Remaining capacity | 15% |

See the [allocation review](docs/allocation_review.md) and
[buyer and surplus contract](docs/data_contract.md#surplus-and-alternative-buyers).

## Limitations

These results have no independent real-world validation. Simulated prices,
arrivals and capacities cannot establish buyer commitments or guaranteed
sales. Distances omit roads, traffic and loading delays. Buyer delivery
assumptions use market medians. The ranking does not guarantee maximum
earnings. Delivery is the only deducted cost, so growing and other expenses
must still be accounted for. Shelf-life risk is a heuristic and cannot
establish food safety.

## Verify the setup

Run from the repository root. The dataset validator reads the supplied
files. Do not run the generator as part of verification.

**PowerShell**

```powershell
.\.venv\Scripts\python.exe data/validate_dataset.py
.\.venv\Scripts\python.exe -I -m pytest -o pythonpath=. -q tests
Set-Location frontend
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd run test:browser
```

**Linux and macOS**

```sh
.venv/bin/python data/validate_dataset.py
.venv/bin/python -I -m pytest -o pythonpath=. -q tests
cd frontend
npm run lint
npm test
npm run build
npm run test:browser
```

The isolated browser suite uses port 4173 and intercepted API responses.
For live tests, keep Flask running with the trained pipeline, free port 5173
by stopping the Vite development server, and run `node tests/live.mjs` from
`frontend/` after the build. Both suites use Chrome. The build imports the
tracked metrics and four charts from `reports/demand/`.

In the Phase 9A audit, all 196 backend and ML tests and 8 frontend tests
passed. Lint, the production build and both Chrome suites passed.
The live suite compared four harvests
with the Phase 8B quantities and financial totals, then replayed each request
and compared the complete JSON responses. All four matched.
Both languages were checked across nine views at 1366, 820, 390 and 320 px.
Chrome used an emulated location grant and simulated denial, timeout and
unavailable errors. Physical GPS and screen readers remain untested.
Kannada labels, risk descriptions and financial wording need native-speaker
review. Rendering depends on installed Kannada fonts.
