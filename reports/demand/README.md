# Demand estimation on synthetic data

**Model B is the selected pipeline.** Its holdout MAE improves on the mean
baseline by 231.54 kg (19.25%). Its error remains substantial. A prediction
should not be treated as a purchase commitment or validated real-world demand.

## Protocol

Python 3.13.7 and scikit-learn 1.10.0. Run from the project root with the
pinned environment. The second command redraws charts without fitting models.

```powershell
.\.venv\Scripts\python.exe -m ml.train_model
.\.venv\Scripts\python.exe -m ml.plots
```

Both models used the same 868 training dates (3,976 rows, 2023-01-01 through
2025-05-24) and 218 later test dates (1,024 rows, 2025-05-25 through
2025-12-31). No date crosses the boundary. Both forests use 100 bootstrapped
trees, squared error, unrestricted depth, all features per split, minimum
split size 2, minimum leaf size 1 and seed 42. The pipeline learns one-hot
categories from training rows only. Unknown categories are ignored.
The held-out rows were neither used for tuning nor added to the saved fit.

| Estimator | Fit (s) | Train MAE (kg) | Train RMSE (kg) | Train R² | Test MAE (kg) | Test RMSE (kg) | Test R² |
|---|---:|---:|---:|---:|---:|---:|---:|
| Training mean (6,407.33 kg) | — | 1,176.51 | 1,463.06 | 0.0000 | 1,203.03 | 1,515.16 | −0.0193 |
| A with price | 24.27 | 347.00 | 435.68 | 0.9113 | 950.84 | 1,184.30 | 0.3773 |
| B without price | 20.33 | 357.90 | 449.01 | 0.9058 | 971.49 | 1,211.83 | 0.3480 |

Times cover pipeline fitting and vary by machine. Both forests fit the
training sample much better than later dates. The synthetic generator
adds independent noise and redraws market factors. Only 5,000 of 164,400
possible date, crop and market combinations are observed.

![Holdout errors](comparison.svg)

## Error distribution

Residuals are actual minus predicted kilograms. Positive values mean
underprediction. The small average residual for B hides large errors in
both directions. Predictions tend to compress extreme demand toward the middle.

| Holdout | Mean | 5th percentile | Median | 95th percentile | 90th percentile absolute error |
|---|---:|---:|---:|---:|---:|
| Mean baseline | 208.56 | −1,904.24 | 38.67 | 2,976.26 | 2,480.20 |
| A | −0.15 | −1,919.26 | −33.96 | 2,039.92 | 1,959.84 |
| B | 13.47 | −1,938.22 | 9.88 | 2,173.29 | 2,031.19 |

![Actual and predicted demand](actual.svg)
![Signed residuals](residuals.svg)

## Feature importance and selection

The generator increases price using a shortage term derived from demand.
A gives price 14.18% of impurity reduction, second to district (14.24%).
Its 20.65 kg advantage in test MAE does not establish how much of that
gain is leakage. B avoids this dependency. It still requires an estimate
of arrivals at prediction time.

For B, arrivals (16.05%), district (14.50%) and day of month (11.12%)
lead. Impurity importance can favor continuous variables and identifiers.
Crop and market names duplicate their IDs, so correlated fields can share
importance. These percentages do not measure causal effects.

![Grouped feature importance](importance.svg)

[Metrics and parameters](metrics.json) include both partitions and quantiles.
[Encoded importance](importance.csv) leaves excluded fields blank.
[Holdout predictions](holdout.csv) use the zero-based source CSV row index
excluding the header. All demand values are kilograms. The saved B pipeline
is local only. See [dataset limitations](../../data/README.md) for capacity
exceptions and simulation assumptions.
