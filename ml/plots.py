"""Render SVG charts from the recorded comparison without refitting a model."""

import json
from math import ceil

import numpy as np
import pandas as pd

from ml.train_model import REPORT_DIR

COLORS = {"mean": "#758397", "A": "#b86524", "B": "#10745a"}


def text(x, y, label, anchor="start", size=14):
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
            f'fill="#163a32">{label}</text>')


def bar(x, y, width, height, color):
    return f'<rect x="{x}" y="{y}" width="{width:.2f}" height="{height:.2f}" fill="{color}"/>'


def save(filename, title, subtitle, marks, height=510):
    header = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 {height}" '
              'font-family="Arial, sans-serif" role="img">',
              f'<title>{title} — synthetic data</title>', bar(0, 0, 900, height, "#fafbf6"),
              text(32, 40, title, size=24), text(32, 66, "Synthetic data  /  " + subtitle)]
    (REPORT_DIR / filename).write_text("\n".join(header + marks + ["</svg>"]) + "\n",
                                      encoding="utf-8")


def scatter(data):
    low = int(data.min().min() // 2000) * 2000
    high = ceil(data.max().max() / 2000) * 2000
    scale = 320 / (high - low)
    marks = []
    for left, model in [(80, "A"), (520, "B")]:
        marks.append(text(left, 103, "Model " + model, size=17))
        for tick in range(low, high + 1, 2000):
            x = left + (tick - low) * scale
            y = 440 - (tick - low) * scale
            marks.extend([bar(x, 120, 1, 320, "#d7e3df"), bar(left, y, 320, 1, "#d7e3df"),
                          text(x, 463, tick, "middle", 12), text(left - 8, y + 4, tick, "end", 12)])
        marks.append(f'<path d="M{left} 440l320 -320" stroke="#344f47" stroke-dasharray="5 4"/>')
        for actual, predicted in zip(data.actual, data[model]):
            x = left + (actual - low) * scale
            y = 440 - (predicted - low) * scale
            marks.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" opacity=".38" fill="{COLORS[model]}"/>')
    marks.append(text(450, 492, "Actual demand (kg)", "middle"))
    save("actual.svg", "Predicted demand (kg) versus actual demand",
         "Holdout observations. The dashed line shows exact predictions.", marks)


def histogram(data):
    errors = {key: data.actual - data[key] for key in ("A", "B")}
    limit = ceil(max(abs(v).max() for v in errors.values()) / 1000) * 1000
    edges = np.arange(-limit, limit + 500, 500)
    counts = {k: np.histogram(v, edges)[0] for k, v in errors.items()}
    top = ceil(max(c.max() for c in counts.values()) / 50) * 50
    step = 760 / (len(edges) - 1)
    marks = []
    for value in range(0, top + 1, 50):
        y = 430 - value * 300 / top
        marks.extend([text(65, y + 5, value, "end"), bar(75, y, 760, 1, "#d7e3df")])
    for i, edge in enumerate(edges):
        x = 75 + i * step
        if edge % 1000 == 0:
            marks.append(text(x, 455, edge, "middle"))
        if i == len(edges) - 1:
            break
        for offset, model in enumerate(counts):
            h = counts[model][i] * 300 / top
            marks.append(bar(x + 2 + offset * step / 2, 430 - h, step / 2 - 3, h, COLORS[model]))
    marks.extend([text(75, 107, "Rows per 500 kg bin"), text(450, 490, "Actual minus predicted (kg)", "middle")])
    save("residuals.svg", "Holdout residual distribution",
         "Orange = A, green = B. Positive residuals indicate underestimated demand.", marks)


def comparison(report):
    marks = []
    for i, metric in enumerate(["MAE (kg)", "RMSE (kg)"]):
        y = 105 + i * 196
        marks.append(text(32, y, metric, size=18))
        for j, key in enumerate(COLORS):
            value = report["test"][key][metric]
            width = 630 * value / max(report["test"][k][metric] for k in COLORS)
            row = y + 20 + j * 45
            marks.extend([text(32, row + 19, "Baseline" if key == "mean" else "Model " + key),
                          bar(130, row, width, 26, COLORS[key]), text(143 + width, row + 19, f"{value:,.2f}")])
    save("comparison.svg", "Forecast error on the same holdout",
         "Lower is better. Baseline uses the training mean. A includes price. B excludes price.", marks)


def importance(weights):
    marks = []
    fields = list(weights["B"]) + ["price_per_kg"]
    peak = max(max(values.values()) for values in weights.values())
    for i, field in enumerate(fields):
        y = 94 + i * 46
        marks.append(text(160, y + 19, field, "end"))
        for offset, key in enumerate(["A", "B"]):
            value = weights[key].get(field)
            row = y + offset * 17
            if value is None:
                marks.append(text(180, row + 12, "Excluded", size=12))
                continue
            width = 590 * value / peak
            marks.extend([bar(180, row, width, 13, COLORS[key]),
                          text(190 + width, row + 12, f"{value:.2%}", size=12)])
    save("importance.svg", "Feature importance by input",
         "Orange = A, green = B. Impurity reduction summed across one-hot columns.", marks, 660)


if __name__ == "__main__":
    metrics = json.loads((REPORT_DIR / "metrics.json").read_text(encoding="utf-8"))
    holdout = pd.read_csv(REPORT_DIR / "holdout.csv", index_col=0)
    scatter(holdout)
    histogram(holdout)
    comparison(metrics)
    importance(metrics["importance"])
