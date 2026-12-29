#!/usr/bin/env python3
"""Trains the load model on made-up data, and a smaller one that says why. Writes down what XGBoost itself answers.

    pip install xgboost==3.5.0 numpy && python3 model/train.py
"""
import json
import pathlib

import numpy as np
import xgboost as xgb

HERE = pathlib.Path(__file__).resolve().parent
NAMES = ["hour", "weekday", "temperature", "cloud"]


def data(seed, n):
    """Load in kW: a peak at noon, less at the weekend, more when it is cold or grey."""
    rng = np.random.default_rng(seed)
    x = np.c_[rng.integers(0, 24, n), rng.integers(0, 7, n), rng.normal(8, 9, n), rng.random(n)].astype("f4")
    load = 300 + 80 * np.sin((x[:, 0] - 6) / 24 * 2 * np.pi) - 40 * (x[:, 1] > 4) - 3 * x[:, 2] + 30 * x[:, 3]
    load = (load + rng.normal(0, 12, n)).astype("f4")
    # One sensor in twenty says nothing, so that the trees learn what to do then.
    x[rng.random(x.shape) < 0.05] = np.nan
    return x, load


x, load = data(1, 6000)
params = {"max_depth": 5, "eta": 0.15, "seed": 0, "objective": "reg:quantileerror", "quantile_alpha": [0.1, 0.5, 0.9]}
model = xgb.train(params, xgb.DMatrix(x, load, feature_names=NAMES), 60)
model.save_model(HERE / "load.json")

test, _ = data(2, 100)
want = model.predict(xgb.DMatrix(test, feature_names=NAMES))
with open(HERE / "cases.txt", "w") as f:
    f.write("# hour weekday temperature cloud | low mid high, as XGBoost 3.5.0 says. nan: the sensor is silent.\n")
    for row, band in zip(test, want):
        f.write(" ".join(repr(float(v)) for v in [*row, *band]) + "\n")

# Three quantiles in one model cannot be explained column by column. So this one knows only the middle, and says what moved it.
params = {"max_depth": 4, "eta": 0.2, "seed": 0, "objective": "reg:quantileerror", "quantile_alpha": 0.5}
model = xgb.train(params, xgb.DMatrix(x, load, feature_names=NAMES), 30)
model.save_model(HERE / "why.json")
want = model.predict(xgb.DMatrix(test, feature_names=NAMES), pred_contribs=True, approx_contribs=True)
with open(HERE / "why.txt", "w") as f:
    f.write("# hour weekday temperature cloud | what each of them moved, and the base, as XGBoost 3.5.0 says.\n")
    for row, moved in zip(test, want):
        f.write(" ".join(repr(float(v)) for v in [*row, *moved]) + "\n")
