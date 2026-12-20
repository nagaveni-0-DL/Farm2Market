# Market allocation — Phase 5A review and Phase 5B service

The merged package is a collection of Python functions. It performs no file
reads, model calls, HTTP requests, inventory reservations or surplus actions.
The Phase 5B backend service coordinates these functions. The original Phase
5A measurements below are retained for comparison.

## Public interfaces

`backend.allocation` re-exports the following nine functions and
`DEFAULT_RANKING_WEIGHTS`. Ranking uses Python math and typing. Allocation
reuses ranking's number and field validators and revenue helper.

| Function and inputs | Result |
| --- | --- |
| `calculate_haversine_distance(lat1, lon1, lat2, lon2)` | Great-circle km from decimal degrees, Earth radius 6,371 km |
| `calculate_transport_cost(distance_km, quantity_kg, cost_per_kg_per_km)` | INR for the shipment |
| `calculate_travel_time_hours(distance_km, average_speed_kmph)` | Transit hours |
| `calculate_freshness_score(travel_time_hours, shelf_life_days)` | Fraction of life remaining after transit, clipped to [0, 1] |
| `calculate_revenue_metrics(quantity_kg, price_per_kg, distance_km, cost_per_kg_per_km)` | Dictionary with gross_revenue, transport_cost, net_revenue and net_price_per_kg |
| `rank_markets(farmer_lat, farmer_lon, crop_id, markets, transport_profiles, demand_records, crop_info, weights=None, *, exclusions=None)` | Descending list with IDs, market name, district, price, demand, capacity, effective capacity, distance, speed, time, rate, unit cost, net price, freshness and score |
| `allocate_harvest_greedy(harvest_kg, ranked_markets, *, skip_unprofitable=False)` | Allocation summary in caller-supplied priority order |
| `allocate_harvest_fixed(harvest_kg, markets, fixed_shares=None)` | Allocation summary using equal or normalized nonnegative shares keyed by ID. No redistribution of capped shares |
| `compare_allocations(harvest_kg, ranked_markets, fixed_shares=None, *, skip_unprofitable=False)` | fixed, optimized (greedy) and comparison dictionaries. Deltas are greedy minus fixed for allocated kg, surplus kg, gross, transport and net |

Both summaries contain strategy, harvest_kg, total_allocated_kg, unallocated_kg,
total_gross_revenue, total_transport_cost, total_net_revenue and allocations.
Each allocation gives market ID/name, allocated kg, demand, capacity, gross,
transport and net. Zero allocations are included. Join by ID for route and score
fields. The optional loss filter affects only greedy in a comparison.

## Ranking and accounting

For each candidate, rank_markets joins transport by ID and averages all matching
crop-market prices and demands separately. It ignores dates and arrivals.
Providing all historical rows yields historical means, never a current forecast.
One forecast record per candidate avoids this aggregation issue.

For distance d in km, rate r in INR/kg/km, speed v in km/h, price p in INR/kg,
quantity q in kg and remaining days L, the calculations are:

```text
hours = d / v
freshness = clamp(1 - hours / (24 × L), 0, 1)
unit net = p - d × r
score = 0.40 N(max(0, unit net)) + 0.25 N(demand)
      + 0.20 freshness + 0.15 N(capacity)
q = min(remaining harvest, supplied demand, supplied capacity)
gross = q × p
freight = q × d × r
net = gross - freight
```

N uses candidate min–max scaling. For effectively constant values it returns
one if positive and zero otherwise. Freshness is used directly. Custom weights
override individual defaults and the merged set is divided by its positive sum.
Four-decimal scores tie-break by higher unit net, then higher effective capacity
(minimum demand and capacity), then descending ID. Scores depend on the candidate
set. Raw capacity can benefit a market even when demand is low.

Units are consistent. Haversine approximates straight-line surface distance,
not road distance. Fixed speeds omit congestion, loading and queue time.
There are no fixed vehicle fees, handling charges or production costs.
Net means sales less modeled transport only. Ranking uses net per kg and
multiple objectives, so greedy does not guarantee maximum total net revenue.

## Reproducible scenario

Run `.\.venv\Scripts\python.exe -I -m pytest -o pythonpath=. -q -s -rx tests/test_allocation_integration.py`.
The model-dependent cases skip if the ignored local pipeline is absent.
Actual Model B estimates use C001 Tomato, 2026-10-05 (Post-Monsoon), farm
13.1367, 78.1292 and three days remaining out of seven. Prices and arrivals
are explicit simulation assumptions. No market feed or historical fallback
was used. The exercise uses predicted total demand and nominal daily capacity
directly to measure current behavior. These are not verified free slots.

| Rank | Market | Assumed INR/kg | Assumed arrivals kg | Predicted kg | Capacity kg | km | Hours | Unit net INR/kg | Score |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | M011 Bengaluru Market 1 | 34 | 8,000 | 6,325.6996 | 40,000 | 72.6513 | 2.8603 | 31.5880 | 0.9921 |
| 2 | M001 Kolar Market 1 | 30 | 7,200 | 5,956.3774 | 35,500 | 11.2806 | 0.4029 | 29.5443 | 0.4253 |
| 3 | M021 Mysuru Market 1 | 32 | 6,500 | 5,383.4945 | 33,500 | 191.9888 | 4.8360 | 29.3890 | 0.1866 |

| Scenario | Harvest kg | Allocated kg | Remaining kg | Gross INR | Freight INR | Net INR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Zero | 0 | 0 | 0 | 0 | 0 | 0 |
| One destination | 1,000 | 1,000 | 0 | 34,000 | 2,412.0232 | 31,587.9768 |
| Competing markets | 10,000 | 10,000 | 0 | 325,302.7984 | 16,932.2457 | 308,370.5527 |
| Demand exhausted | 30,000 | 17,665.5715 | 12,334.4285 | 566,036.9324 | 32,028.8317 | 534,008.1007 |
| Hypothetical 100 kg free per market | 1,000 | 300 | 700 | 9,600 | 547.8807 | 9,052.1193 |
| Hypothetical zero free space | 1,000 | 0 | 1,000 | 0 | 0 | 0 |

For the 10,000 kg case M011 takes 6,325.6996 kg and M001 takes 3,674.3004 kg.
Tests independently recompute each shipment and verify conservation in the
table. A separate 400 kg shipment over 25 km at 0.025 INR/kg/km costs
250 INR and takes 0.625 hours at 40 km/h.

## Phase 5B implementation

The supported analysis entry point is `backend.services.harvest_service.analyze_harvest(request)`.
See the [input and result contract](data_contract.md#harvest-analysis-service).
There is no HTTP route, reservation, frontend integration or buyer matching.

### Precision and comparison

One integer unit is 0.0001 kg. Reject negative, nonfinite, boolean and
over-precision harvest quantities. Subtract explicit commitments before
flooring positive limits to whole units. Use decimal representations of the
supplied numbers so binary floating-point multiplication cannot create an
extra unit. The accepted harvest in units equals allocated plus unallocated
units. Revenue and transport use actual quantities and four-decimal INR
rounding. Compare serialized kg amounts at four decimal places.

Fixed allocation divides whole units in proportion to shares (equal for the
service). Floor each target and award remaining units in descending order
of fractional remainder, breaking ties by ascending market ID. Only then
apply demand and capacity caps. Unusable shares stay unallocated. The old
2 kg three-way case now yields 0.6667, 0.6667 and 0.6666 kg. A harvest
of 0.00012 kg is invalid. A free slot of 0.00006 kg permits no whole unit.

### Eligibility and ranking

The service always supplies an exclusions list to rank_markets. This enables
filtering before any normalization. Omitting the argument retains the original
all-candidate diagnostic mode for direct callers. The service excludes every
zero remaining demand or capacity, transit duration at least the remaining
lifetime (including expired produce), and unit price less than or equal to
freight per kg. All applicable reasons are recorded. The comparisons use the
four-decimal Haversine distance and avoid rounding hours or net price before
the eligibility decision. No records or scores are invented for missing inputs.

Model B is loaded once per analysis. Price is retained for revenue only.
The service supplies one forecast per market. Expected arrivals influence the
forecast but are never automatically deducted. Remaining crop demand uses
only declared demand already met. Remaining capacity uses all-crop daily
usage. Missing commitments default to zero with warnings. Neither limit is
verified available inventory. Historical medians and fallback details are
documented in the data contract.

Both strategies use identical filtered candidates, with 40% unit profitability,
25% remaining demand, 20% freshness and 15% remaining capacity for the
weighted ranking. Greedy follows this order. No global optimum is guaranteed.
The service returns the greedy balance for a later surplus handoff.

### Actual 50-market scenarios

Same C001 farm, date and remaining life as the Phase 5A scenario, but no
market overrides, no subset and no commitments. All 50 qualified. Level 1
supplied 49 estimates. M006 used level 2 (39 prior observations). No quote
or forecast is live. Results use the deployed synthetic Model B.

| Harvest kg | Strategy | Shipped kg | Balance kg | Gross INR | Transport INR | Net INR |
|---:|---|---:|---:|---:|---:|---:|
| 10,000 | Greedy | 10,000 | 0 | 331,390.5380 | 6,961.3527 | 324,429.1853 |
| 10,000 | Fixed | 10,000 | 0 | 294,222.0000 | 20,894.6570 | 273,327.3430 |
| 300,000 | Greedy | 284,806.7361 | 15,193.2639 | 8,390,678.7015 | 571,448.8129 | 7,819,229.8886 |
| 300,000 | Fixed | 277,518.5839 | 22,481.4161 | 8,170,120.2098 | 561,048.3362 | 7,609,071.8736 |

For 10,000 kg, greedy sent 6,549.4191 kg to M017 and 3,450.5809 kg to
M006. M017's historical median relied on only two observations. Fixed sent
200 kg per market. For 300,000 kg both strategies used 50 markets. Greedy
shipped 7,288.1522 kg more and incurred 10,400.4767 INR more freight.

The model was trained through May 24, 2025. Earlier analysis dates exercise
the point-in-time median filter but do not constitute leakage-free historical
backtesting of that already fitted model. Road travel, loading, queues,
production costs and live market commitments are outside this simulation.

Verification with the saved model and canonical catalogues passed all 125
tests in 9.66 seconds, including the two former rounding regressions. Run
`.\.venv\Scripts\python.exe -I -m pytest -o pythonpath=. -q tests -ra` from
the repository root. The integration cases require the local ignored pipeline.
