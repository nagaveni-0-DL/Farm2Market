# Farm2Market frontend

This React and Vite dashboard lets farmers estimate market demand, plan a
harvest, compare delivery costs and review simulated buyers for leftover
crops. Technical Insights displays saved Random Forest evaluation results.

[Project guide](../README.md) · [Dashboard gallery](../docs/dashboard.md#phase-8c-screenshots) ·
[API contract](../docs/data_contract.md) · [Model evaluation](../reports/demand/README.md)

## Start the dashboard

1. Follow the [root installation guide](../README.md#installation). A fresh
   clone needs the [training step](../README.md#reproduce-the-demand-model)
   because Git ignores the Joblib model. Start [Flask](../README.md#run-locally)
   in a separate terminal and check the [model status](http://127.0.0.1:5002/api/model/status).
2. Use Node.js `^20.19.0 || >=22.12.0` with npm. From the repository root,
   enter `frontend/` and install the locked dependencies if you have not
   already done so.
3. Start the development server and open [Farm2Market](http://localhost:5173).
   Check that the API, catalogues and model are ready in **Harvest summary**.

**Windows PowerShell**

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --port 5173 --strictPort
```

**Linux and macOS**

```sh
cd frontend
npm ci
npm run dev -- --port 5173 --strictPort
```

## Configure the API

The default address is `http://127.0.0.1:5002`. For an override, copy
[.env.example](.env.example) to `.env.local` in this directory using
`Copy-Item .env.example .env.local` in PowerShell or
`cp .env.example .env.local` in a POSIX shell. Set `VITE_API_BASE_URL`
to the server origin. The client adds `/api` to its requests.

Restart the dev server or rebuild after changing the value. Keep local
configuration out of Git and never put credentials in browser-visible
`VITE_*` variables. Flask allows frontend origins on port 5173 at
`localhost` and `127.0.0.1`. The default preview port 4173 is suitable for
the isolated browser tests, which intercept requests.

## English and Kannada

The language switch saves the selected language in localStorage. The
[dictionary](src/language.js) translates farmer-facing labels and units.
Requests retain canonical crop IDs, district names and other backend values.
Technical details and model charts remain in English. Use a system font
with Kannada support.

**Sell my crops** suggests freshness from the crop catalogue. Select a
district for an approximate location, request device location explicitly,
or enter coordinates under **Advanced Location Settings**. Confirm the
district and the API address before submitting. **Save draft** stores the
plan, including location, in this tab’s sessionStorage. Editing the plan
clears the previous results. Recommendations do not confirm sales.

## Development and testing

Run the following from `frontend/`. Use `npm.cmd` in PowerShell if the
PowerShell npm shim is blocked.

| Command | What it checks or starts |
| --- | --- |
| `npm run dev -- --port 5173 --strictPort` | React with live module updates |
| `npm run lint` | Oxlint checks |
| `npm test` | Node tests for dates, harvest validation and allocation helpers |
| `npm run build` | Production bundle in ignored `dist/` |
| `npm run preview -- --port 5173 --strictPort` | Built dashboard with the local API |
| `npm run test:browser` | Isolated Chrome tests on 4173 using the production build |
| `node tests/live.mjs` | Chrome tests on 5173 against Flask and the trained model |

Build before either browser suite. Keep the tracked
[metrics and four SVG charts](../reports/demand/) available at build time.
Both suites use an installed Google Chrome through Playwright Core. Free
the relevant port before running each suite. For live checks, keep Flask
running at the address used during the build. Leave `REVIEW_SCREENSHOT`
unset for normal verification. Setting it to `1` for the live suite
refreshes the [Phase 8C screenshots](../docs/dashboard.md#phase-8c-screenshots).

See the [full verification workflow](../README.md#verify-the-setup) for
dataset, backend and ML tests.
