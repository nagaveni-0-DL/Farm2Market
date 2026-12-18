# Farm2Market

Farm2Market aims to help farmers allocate harvests across markets and reduce
surplus. The current project contains a Flask health endpoint and a React
starter. Allocation, surplus management and model training are planned.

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
| frontend/ | React starter, Vite configuration and npm lockfile |
| data/ | Synthetic dataset documentation and future datasets |
| ml/models/ | Local model artifacts, excluded from Git |
| tests/ | Backend tests |
| docs/ | Future project documentation |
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
.\.venv\Scripts\python.exe backend/app.py
```

Open [the health endpoint](http://127.0.0.1:5000/api/health).
The expected HTTP 200 response is `{"status":"ok","project":"Farm2Market"}`.

Start Vite in a second terminal from the repository root.

```powershell
Set-Location frontend
npm.cmd run dev
```

Open the local URL printed by Vite, usually http://localhost:5173.
The starter page runs independently of the API.

## Verify the setup

From the repository root, run the health test and production build.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests
Set-Location frontend
npm.cmd run build
```

Vite writes the production bundle to `frontend/dist/`.
