# Farm2Market dashboard

Follow the [Windows startup instructions](../README.md#run-locally).
Use the current Flask app with the saved Model B and canonical data.
## Phase 8B — Planning a sale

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

## Approximate district locations

These published reference points are proxies for the district. They do not
identify a village, farm, district boundary or route. The district stays
user-selected with device or advanced coordinates. Use **Use district
estimate** to replace those coordinates. Only the explicit device button
requests browser permission. No reverse geocoder or map service is called
by the app. Location needs browser support and a secure context or localhost.

| District and source | Latitude | Longitude |
| --- | ---: | ---: |
| [Kolar](https://investkarnataka.co.in/our-districts/kolar/) | 13.13 | 78.12 |
| [Bengaluru](https://en.wikipedia.org/wiki/Bangalore) | 12.97889 | 77.59167 |
| [Mysuru](https://en.wikipedia.org/wiki/Mysore) | 12.30861 | 76.65306 |
| [Tumakuru](https://en.wikipedia.org/wiki/Tumkur) | 13.34 | 77.1 |
| [Chikkaballapur](https://investkarnataka.co.in/our-districts/chikkaballapur/) | 13.435455 | 77.731476 |

The synthetic generator uses a different Chikkaballapur longitude. Existing
market and buyer data remain unchanged. The regression examples below use
advanced coordinates, so choosing an approximate district can change results.

## Reading the results

1. Review the market ranking and fixed versus greedy comparison. The chart
   shows up to five largest shipments and the table includes all eligible
   markets. Only positive quantities count as shipments. Fixed is a separate
   comparator and never contributes to revenue totals.
2. Delivery costs includes recommended deliveries to both destination types.
   Distances are geographical estimates. Speed and freight rates for buyers
   are simulated from market medians. Net estimates deduct freight only.
3. Leftover crops shows the initial balance and risk, buyer recovery and final
   balance. A partial primary allocation may still have zero final surplus.
   Recovery is inapplicable if there was no initial surplus. The buyers
   view shows the selected crop accepted by each eligible buyer. These
   recommendations reserve no capacity and confirm no orders.

## Browser verification

All 196 backend and ML tests and 8 frontend unit tests passed. Lint, the
production build, isolated Chrome checks and live Flask checks passed.
Both languages were checked across nine views at 1366, 820, 390 and 320 px.
Chrome used an emulated location grant and simulated denial, timeout and
unavailable errors. Physical GPS and screen readers remain untested.
Kannada labels, risk descriptions and financial wording need native-speaker
review. Rendering depends on installed Kannada fonts.

The live production preview used 127.0.0.1:5173 and a separate instance of
the current Flask application at 127.0.0.2:5002. This kept the default address free for other sessions. The default build still
targets 127.0.0.1:5002. See [verification commands](../README.md#verify-the-setup).

Tomato C001, Kolar (13.1367, 78.1292), 2026-10-05, three days remaining
except the final row. Each response was HTTP 200. Chrome checked the
rendered quantities, recovery and financial totals against the response.

| Harvest kg | Primary kg | Buyer kg | Final kg | Gross INR | Freight INR | Net INR |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10000 | 10000 | 0 | 0 | 331390.538 | 6961.3527 | 324429.1853 |
| 300000 | 284806.7361 | 15193.2639 | 0 | 9253418.1118 | 595518.6387 | 8657899.4731 |
| 400000 | 284806.7361 | 85000 | 30193.2639 | 12064671.2015 | 712663.4888 | 11352007.7127 |
| 10000 (expired) | 0 | 0 | 10000 | 0 | 0 | 0 |

The standalone forecast retained its price-independent estimate for M001
at 7200 kg arrivals and prices of INR 30 and 50 per kg. Model performance
uses [the saved evaluation](../reports/demand/README.md) bundled by Vite.
Rebuild after updating reports. Model B reduced test MAE by 19.25% versus
the training mean, but later records had substantially larger errors than
training records. Synthetic results cannot validate field performance.

## Phase 8C verification

All 196 backend and ML tests and 8 frontend tests passed. Lint, the production
build and both Chrome suites passed. The live suite compared four harvests
with the Phase 8B quantities and financial totals, then replayed each request
and compared the complete JSON responses. All four matched.

Chrome checked nine sections in two languages at 1366, 820, 390 and 320 px
with a 900 px viewport height. Checks covered horizontal overflow, clipping
of key text and buttons, 44 px minimum planner and header control sizes,
and loading all four saved charts. The isolated suite also tested Space,
Tab, Enter, Escape, visible focus and reduced motion on the language switch.

Selected foreground and background contrast ratios from the CSS variables
were 12.08:1 for white on forest, 6.38:1 for gold on forest, 9.52:1 for
forest on sage, 5.69:1 for muted text on cream and 4.44:1 for input borders
on white. These checks do not constitute a full accessibility audit.

## Phase 8C screenshots

The current planner uses text-only crop choices. The live browser suite checks
all three crops and their suggested freshness periods in both languages.
Desktop captures use 1366 px and mobile captures use 390 px. The desktop
planner uses 300000 kg. Mobile and result screens use 400000 kg. The
evaluation and project background remain in English.

| Screen | English | ಕನ್ನಡ |
| --- | --- | --- |
| Sell my crops | [English](screenshots/8c-planner.png) | [ಕನ್ನಡ](screenshots/8c-planner-kn.png) |
| Harvest summary | [English](screenshots/8c-overview-en.png) | [ಕನ್ನಡ](screenshots/8c-overview-kn.png) |
| Where to sell | [English](screenshots/8c-allocation-en.png) | [ಕನ್ನಡ](screenshots/8c-allocation-kn.png) |
| Delivery costs | [English](screenshots/8c-transport-en.png) | [ಕನ್ನಡ](screenshots/8c-transport-kn.png) |
| Leftover crops | [English](screenshots/8c-surplus-en.png) | [ಕನ್ನಡ](screenshots/8c-surplus-kn.png) |
| Other buyers | [English](screenshots/8c-buyers-en.png) | [ಕನ್ನಡ](screenshots/8c-buyers-kn.png) |
| Mobile leftovers | [English](screenshots/8c-mobile-surplus-en.png) | [ಕನ್ನಡ](screenshots/8c-mobile-surplus-kn.png) |
| Model performance | [English](screenshots/8c-performance-en.png) | [ಕನ್ನಡ](screenshots/8c-performance-kn.png) |
| Market demand | [English](screenshots/8c-forecast-en.png) | [ಕನ್ನಡ](screenshots/8c-forecast-kn.png) |
| About | [English](screenshots/8c-about-en.png) | [ಕನ್ನಡ](screenshots/8c-about-kn.png) |
| Mobile planner | [English](screenshots/8c-mobile-planner-en.png) | [ಕನ್ನಡ](screenshots/8c-mobile-planner-kn.png) |
| Mobile recommendations | [English](screenshots/8c-mobile-allocation-en.png) | [ಕನ್ನಡ](screenshots/8c-mobile-allocation-kn.png) |

## Phase 8B screenshots

| Screen | English | ಕನ್ನಡ |
| --- | --- | --- |
| Sell my crops | [English](screenshots/8b-planner.png) | [ಕನ್ನಡ](screenshots/8b-planner-kn.png) |
| Harvest summary | [English](screenshots/8b-overview-en.png) | [ಕನ್ನಡ](screenshots/8b-overview-kn.png) |
| Where to sell | [English](screenshots/8b-allocation-en.png) | [ಕನ್ನಡ](screenshots/8b-allocation-kn.png) |
| Delivery costs | [English](screenshots/8b-transport-en.png) | [ಕನ್ನಡ](screenshots/8b-transport-kn.png) |
| Leftover crops | [English](screenshots/8b-surplus-en.png) | [ಕನ್ನಡ](screenshots/8b-surplus-kn.png) |
| Other buyers | [English](screenshots/8b-buyers-en.png) | [ಕನ್ನಡ](screenshots/8b-buyers-kn.png) |
| Mobile leftovers | [English](screenshots/8b-mobile-surplus-en.png) | [ಕನ್ನಡ](screenshots/8b-mobile-surplus-kn.png) |
| Model performance | [English](screenshots/8b-performance-en.png) | [ಕನ್ನಡ](screenshots/8b-performance-kn.png) |

The planner uses 300000 kg and the result views use 400000 kg.
Mobile captures show 390 px. Technical charts remain in English.

## Original Phase 8 screenshots

The planner shows the 300000 kg draft. Result views use 400000 kg.
The screenshots are viewport captures. Scroll to see additional rows and charts.

![Harvest planner](screenshots/planner.png)
![Overview](screenshots/overview.png)
![Market allocation](screenshots/allocation.png)
![Transportation](screenshots/transport.png)
![Surplus](screenshots/surplus.png)
![Alternative buyers](screenshots/buyers.png)
![Model performance](screenshots/performance.png)
![Surplus at 390 pixels](screenshots/mobile-surplus.png)
