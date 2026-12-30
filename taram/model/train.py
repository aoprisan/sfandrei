#!/usr/bin/env python3
"""Runs made-up races, learns from them how likely a beast is to win, and writes down what LightGBM itself answers.

    pip install lightgbm==4.7.0 numpy && python3 model/train.py

`speeds` is the same rule as `Beast.speed` in race.blood. Change both together.
"""
import pathlib

import lightgbm as lgb
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
NAMES = ["pace", "stamina", "weight", "mud", "best_pace", "mean_pace", "mean_stamina", "mean_weight"]
LEGS, FIELD, LUCK = 6, 4, 900


def speeds(rng, pace, stamina, weight, mud):
    """Thousandths of a tile a second on each leg, of every beast."""
    leg = np.arange(LEGS)
    return pace[..., None] - leg * (100 - stamina[..., None]) * 4 - mud[:, None, None] * weight[..., None] * 60 + rng.integers(-LUCK, LUCK + 1, (*pace.shape, LEGS))


def races(seed, n):
    rng = np.random.default_rng(seed)
    pace, stamina, weight, mud = rng.integers(7000, 9001, (n, FIELD)), rng.integers(0, 101, (n, FIELD)), rng.integers(1, 11, (n, FIELD)), rng.integers(0, 3, n)
    time = (1 / speeds(rng, pace, stamina, weight, mud)).sum(-1)
    won = np.arange(FIELD) == time.argmin(1)[:, None]
    rest = lambda v: (v.sum(1, keepdims=True) - v) / (FIELD - 1)
    best = np.stack([np.delete(pace, i, 1).max(1) for i in range(FIELD)], 1)
    x = np.stack([pace, stamina, weight, np.repeat(mud[:, None], FIELD, 1), best, rest(pace), rest(stamina), rest(weight)], -1)
    return x.reshape(-1, len(NAMES)).astype("f8"), won.reshape(-1).astype("f8")


if __name__ == "__main__":
    x, won = races(1, 20000)
    test, truth = races(2, 5000)
    params = {"objective": "binary", "num_leaves": 15, "learning_rate": 0.1, "seed": 0, "deterministic": True, "force_row_wise": True, "num_threads": 1, "verbose": -1}
    model = lgb.train(params, lgb.Dataset(x, won, feature_name=NAMES), 80)
    model.save_model(HERE / "win.txt")
    guess = model.predict(test)
    with open(HERE / "win.cases", "w") as f:
        f.write(f"# {' '.join(NAMES)} | what LightGBM {lgb.__version__} says\n")
        for row, want in zip(test[:200], guess): f.write(" ".join(repr(float(v)) for v in [*row, want]) + "\n")
    loss = lambda p: float(-np.mean(truth * np.log(p) + (1 - truth) * np.log(1 - p)))
    print(f"log loss on {len(test) // FIELD} races it has not seen: {loss(guess):.3f}, and {loss(np.full(len(truth), 1 / FIELD)):.3f} for one in {FIELD} for everybody")
