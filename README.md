# Farm2Market

Farm2Market aims to help farmers allocate harvests across markets and reduce
surplus. The React dashboard connects to Flask for catalogues and demand
estimates. Final model training, allocation and surplus services are pending.

**Data disclosure** — Development and testing will use synthetic data.
No dataset has been generated yet. Future examples will represent simulated
conditions and should not be treated as observed market outcomes.

## Technology

- React and Vite for the frontend
- Python 3.13, Flask and Flask-CORS for the backend
- pandas, NumPy, scikit-learn and Joblib for planned analysis and modeling
- pytest for backend tests and GitHub for version control

## Repository layout

| Path | Purpose |
| --- | --- |
| backend/ | Flask app, pinned requirements, routes and services |
| frontend/ | React dashboard, browser checks and Vite configuration |
| data/ | Synthetic dataset documentation and future datasets |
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
