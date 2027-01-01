#!/usr/bin/env python3
"""Trains three models on made-up data, and writes down what XGBoost itself answers.

`change.json` is what the plant goes by: how much the load changes to the next hour. `why.json` is a smaller one that says why. `load.json`
knows the load itself, and is for the question about other weather (ADR 0011). ADR 0014 says why the plant does not use that one.

    pip install xgboost==3.5.0 numpy && python3 model/train.py
"""
import json
import pathlib

import numpy as np
import xgboost as xgb

HERE = pathlib.Path(__file__).resolve().parent
NAMES = ["hour", "weekday", "temperature", "cloud"]
# Other names, so that nobody can take one model for the other: then a load would be added to a load.
NEXT = ["next_hour", "next_weekday", "temperature", "cloud"]


def usual(hour, weekday, temperature, cloud):
    """Load in kW: a peak at noon, less at the weekend, more when it is cold or grey."""
    return 300 + 80 * np.sin((hour - 6) / 24 * 2 * np.pi) - 40 * (weekday > 4) - 3 * temperature + 30 * cloud


def some(rng, n): return np.c_[rng.integers(0, 24, n), rng.integers(0, 7, n), rng.normal(8, 9, n), rng.random(n)].astype("f4")


def data(seed, n):
    """What the load is."""
    rng = np.random.default_rng(seed)
    x = some(rng, n)
    load = (usual(*x.T) + rng.normal(0, 12, n)).astype("f4")
    # One sensor in twenty says nothing, so that the trees learn what to do then.
    x[rng.random(x.shape) < 0.05] = np.nan
    return x, load


def changes(seed, n):
    """How much it changes to the next hour, whose name is in the row. The weather is that of now, and the next hour's is nearer to the usual."""
    rng = np.random.default_rng(seed)
    x = some(rng, n)
    hour, weekday, temperature, cloud = x.T
    before = np.where(hour == 0, (weekday + 6) % 7, weekday)
    then = usual(hour, weekday, temperature + (8 - temperature) * 0.05 + rng.normal(0, 0.7, n), np.clip(cloud + (0.5 - cloud) * 0.2 + rng.normal(0, 0.1, n), 0, 1))
    change = (then - usual((hour + 23) % 24, before, temperature, cloud) + rng.normal(0, 12, n)).astype("f4")
    x[rng.random(x.shape) < 0.05] = np.nan
    return x, change


def words(file, head, rows, said):
    with open(HERE / file, "w") as f:
        f.write(f"# {head}, as XGBoost 3.5.0 says. nan: the sensor is silent.\n")
        for row, one in zip(rows, said): f.write(" ".join(repr(float(v)) for v in [*row, *one]) + "\n")


BAND = {"max_depth": 5, "eta": 0.15, "seed": 0, "objective": "reg:quantileerror", "quantile_alpha": [0.1, 0.5, 0.9]}
for make, names, file, cases in [(data, NAMES, "load.json", "cases.txt"), (changes, NEXT, "change.json", "change.txt")]:
    x, y = make(1, 6000)
    model = xgb.train(BAND, xgb.DMatrix(x, y, feature_names=names), 60)
    model.save_model(HERE / file)
    test, _ = make(2, 100)
    words(cases, f"{' '.join(names)} | low mid high", test, model.predict(xgb.DMatrix(test, feature_names=names)))

# Three quantiles in one model cannot be explained column by column. So this one knows only the middle of the change, and says what moved it.
x, y = changes(1, 6000)
model = xgb.train({"max_depth": 4, "eta": 0.2, "seed": 0, "objective": "reg:quantileerror", "quantile_alpha": 0.5}, xgb.DMatrix(x, y, feature_names=NEXT), 30)
model.save_model(HERE / "why.json")
test, _ = changes(2, 100)
words("why.txt", f"{' '.join(NEXT)} | what each of them moved, and the base", test, model.predict(xgb.DMatrix(test, feature_names=NEXT), pred_contribs=True, approx_contribs=True))
