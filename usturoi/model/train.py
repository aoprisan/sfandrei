#!/usr/bin/env python3
"""Trains two models on a made-up kitchen, and writes down what LightGBM itself answers.

    pip install lightgbm==4.7.0 numpy && python3 model/train.py

`cook.txt` guesses the seconds a dish takes, `late.txt` the chance that it takes more than a quarter longer than usual.
Dish and station are categories: their numbers are names, not amounts.
"""
import pathlib

import lightgbm as lgb
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
NAMES = ["dish", "station", "hour", "queue"]
# What each dish usually takes, in seconds. The order has no meaning, so that only a split on categories fits it well.
USUAL = np.array([840, 420, 60, 600, 180, 900, 300, 120])
STATION = np.array([0, 1, 2, 0, 2, 3, 1, 2])


def data(seed, n):
    rng = np.random.default_rng(seed)
    dish = rng.integers(0, len(USUAL), n)
    hour = rng.integers(11, 24, n)
    rush = (hour >= 19) & (hour <= 21)
    queue = rng.poisson(np.where(rush, 6, 2))
    # The grill (0) suffers most from a queue, the cold station (2) hardly at all.
    slow = np.array([0.06, 0.04, 0.01, 0.03])[STATION[dish]]
    ratio = 1 + slow * queue + rng.normal(0, 0.06, n)
    x = np.c_[dish, STATION[dish], hour, queue].astype("f8")
    return x, USUAL[dish] * ratio, (ratio > 1.25).astype("f8")


x, seconds, late = data(1, 8000)
test, _, _ = data(2, 200)
# A dish that no model has seen, and a queue that nobody counted.
test[0, 0] = 99
test[1, 3] = np.nan
common = {"num_leaves": 15, "learning_rate": 0.15, "seed": 0, "deterministic": True, "force_row_wise": True, "num_threads": 1, "verbose": -1}
for name, target, params in [("cook", seconds, {"objective": "regression"}), ("late", late, {"objective": "binary"})]:
    model = lgb.train({**common, **params}, lgb.Dataset(x, target, feature_name=NAMES, categorical_feature=[0, 1]), 60)
    model.save_model(HERE / f"{name}.txt")
    with open(HERE / f"{name}.cases", "w") as f:
        f.write(f"# {' '.join(NAMES)} | what LightGBM {lgb.__version__} says\n")
        for row, want in zip(test, model.predict(test)):
            f.write(" ".join(repr(float(v)) for v in [*row, want]) + "\n")
