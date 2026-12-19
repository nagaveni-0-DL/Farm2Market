# Farm2Market

Farm2Market aims to help farmers allocate harvests across markets and reduce
surplus. The React dashboard connects to Flask for catalogues and demand
estimates. The demand estimator uses Model B without price. Allocation and
surplus services are pending.

**Data disclosure** — The five [submitted datasets](data/README.md) are
synthetic. Their simulation assumptions and limitations are documented there.

## Technology

- React and Vite for the frontend
- Python 3.13, Flask and Flask-CORS for the backend
- pandas, NumPy, scikit-learn and Joblib for demand estimation
- pytest for backend tests and GitHub for version control

## Repository layout

| Path | Purpose |
| --- | --- |
| backend/ | Flask app, pinned requirements, routes and services |
| frontend/ | React dashboard, browser checks and Vite configuration |
| data/ | Synthetic datasets, documentation, generator and validator |
| ml/models/ | Local model artifacts, excluded from Git |
| tests/ | Backend tests |
| docs/ | Data contract and API examples |
| PROGRESS.md | Decisions, responsibilities, tests and open work |

## Local setup on Windows

Use PowerShell from the repository root with Python 3.13, Node.js and npm
installed. This setup was tested with Node.js 26.13.0 and npm 11.20.0.
Create the environment once on a fresh checkout. No activation is required.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
Set-Location frontend
npm.cmd ci
Set-Location ..
```

## Reproduce the demand model

On a fresh checkout run these commands from the root after installing the
pinned dependencies. Training replaces the local pipeline and comparison
files. No dataset generation is needed.

```powershell
.\.venv\Scripts\python.exe -m ml.train_model
.\.venv\Scripts\python.exe -m ml.plots
```

Both 100-tree forests use seed 42 and the same chronological holdout.
The training-mean baseline, A with price and B without price achieved
holdout MAE of 1,203.03, 950.84 and 971.49 kg respectively. B excludes
the shortage-derived price signal and saves to the ignored local path
`ml/models/demand.joblib`. Expected arrivals and district led its grouped
importance. Test R² was 0.348 on synthetic data only. See the
[evaluation report](reports/demand/README.md) for errors and limitations.
Price remains required for API compatibility and future revenue calculations.

## Run locally

Start Flask in one terminal from the repository root.

```powershell
.\.venv\Scripts\python.exe -m flask --app backend.app run --port 5002
```

Open [the health endpoint](http://127.0.0.1:5002/api/health).
The expected HTTP 200 response is `{"status":"ok","project":"Farm2Market"}`.

Start Vite in a second terminal from the repository root.

```powershell
Set-Location frontend
npm.cmd run dev -- --port 5173 --strictPort
```

Open the local URL printed by Vite, usually http://localhost:5173.
The dashboard uses http://127.0.0.1:5002 by default. To override this,
copy `frontend/.env.example` to `frontend/.env.local`, edit the URL and
restart Vite. Missing services are shown on the overview.

## Verify the setup

From the repository root, run the tests and production build.
The final browser check requires installed Chrome and a free port 4173.

```powershell
.\.venv\Scripts\python.exe -I -m pytest -o pythonpath=. -q tests
Set-Location frontend
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd run test:browser
```

Vite writes the production bundle to `frontend/dist/`.
