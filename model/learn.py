#!/usr/bin/env python3
"""Makes a model for each site out of its own readings. ADR 0015 says why, and how many readings it takes.

    pip install xgboost==3.5.0 && UTC_OFFSET=2 python3 model/learn.py FOLDER SITE...

FOLDER is where `sfandrei record` writes SITE.csv, and where `sfandrei` with MODELS=FOLDER looks for SITE.json and SITE.why.json.
UTC_OFFSET is that of the plant. Other readings will do as well, such as hourly ones from the grid's operator, if the file has the same columns:

    time,load,temperature,cloud
    2027-01-01T09:35:00Z,431.5,4.5,0.4

Time is when the reading began, in UTC. Load is in kW, cloud from 0 to 1, and a temperature or cloud may be empty.

Trees are used only if they guessed the last quarter of the readings better than "the next hour will be as it is now" did. If not, the model is that
guess, with the margins of this site. It is honest, and a later run with more readings may do better.
"""
import datetime
import os
import pathlib
import sys

import numpy as np
import xgboost as xgb

NEXT = ["next_hour", "next_weekday", "temperature", "cloud"]
QUANTILES = [0.1, 0.5, 0.9]
# As in train.py.
BAND = {"max_depth": 5, "eta": 0.15, "seed": 0, "objective": "reg:quantileerror", "quantile_alpha": QUANTILES}
WHY = {"max_depth": 4, "eta": 0.2, "seed": 0, "objective": "reg:quantileerror", "quantile_alpha": 0.5}
WEEK = 7 * 86400
# Less than this does not even hold one of each weekday, and with less than LEAST_TREES trees lose more often than not (ADR 0015).
LEAST, LEAST_TREES = WEEK, 4 * WEEK


def read(path):
    """The readings by time. Lines that make no sense, such as the half one of a crash, are counted and left out."""
    sums, bad = {}, 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            cells = line.strip().split(",")
            if cells == [""] or cells[0] == "time": continue
            try:
                at = datetime.datetime.fromisoformat(cells[0])
                assert at.tzinfo and len(cells) == 4
                row = np.array([float(c) if c else np.nan for c in cells[1:]])
                assert 0 <= row[0] < np.inf and not np.isinf(row).any()
            except (ValueError, AssertionError):
                bad += 1
                continue
            sums.setdefault(int(at.timestamp()), []).append(row)
    times = np.array(sorted(sums), "i8")
    def mean(rows):
        rows = np.array(rows)
        there = np.isfinite(rows).sum(0)
        return np.where(there > 0, np.nansum(rows, 0) / np.maximum(there, 1), np.nan)
    return times, np.array([mean(sums[t]) for t in times]).reshape(-1, 3), bad


def examples(times, rows, ahead):
    """What was known at each time, and by how much the mean of the next whole hour differed from the load then."""
    hour = times // 3600
    which, place, there = np.unique(hour, return_inverse=True, return_counts=True)
    mean = np.bincount(place, rows[:, 0]) / there
    # An hour with many gaps says little about itself.
    full = there >= 0.75 * np.median(there)
    at = np.minimum(np.searchsorted(which, hour + 1), len(which) - 1)
    good = (which[at] == hour + 1) & full[at]
    local = hour + 1 + ahead
    x = np.c_[local % 24, (local // 24 + 3) % 7, rows[:, 1], rows[:, 2]].astype("f4")
    return times[good], x[good], (mean[at] - rows[:, 0])[good]


def fit(x, y, trees, params=BAND, rounds=60, threads=0):
    """Without `trees` the columns are hidden, so that only the quantiles of `y` are left to learn."""
    hidden = np.random.default_rng(1).random(x.shape) < (0.05 if trees else 1)
    return xgb.train({**params, "nthread": threads}, xgb.DMatrix(np.where(hidden, np.nan, x), y, feature_names=NEXT), rounds)


def guess(model, x): return model.predict(xgb.DMatrix(x, feature_names=NEXT))


def loss(y, band):
    off, q = y[:, None] - np.sort(band, 1), np.array(QUANTILES)
    return np.maximum(q * off, (q - 1) * off).mean()


def learn(times, x, y, threads=0):
    """The model, whether it has trees, and the loss of both ways in the last quarter."""
    if len(times) == 0 or times[-1] - times[0] < LEAST * 0.99: return None, False, None
    late = times >= times[0] + (times[-1] - times[0]) * 0.75
    lost = [loss(y[late], guess(fit(x[~late], y[~late], trees, threads=threads), x[late])) for trees in (False, True)]
    trees = bool(times[-1] - times[0] >= LEAST_TREES * 0.99 and lost[1] < lost[0])
    return fit(x, y, trees, threads=threads), trees, lost


def keep(model, path):
    """All of it or nothing: `watch` may start at any moment."""
    new = path.with_name(path.name + ".new.json")
    model.save_model(new)
    os.replace(new, path)


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    folder, ahead, code = pathlib.Path(sys.argv[1]), int(os.environ.get("UTC_OFFSET", "0")), 0
    for site in sys.argv[2:]:
        if not (folder / f"{site}.csv").exists():
            print(f"{site}: there is no {folder / site}.csv")
            code = 1
            continue
        times, rows, bad = read(folder / f"{site}.csv")
        if bad: print(f"{site}: {bad} lines make no sense and are left out")
        times, x, y = examples(times, rows, ahead) if len(times) else (times, None, None)
        model, trees, lost = learn(times, x, y)
        if model is None:
            print(f"{site}: a week of readings is the least, so there is no model")
            code = 1
            continue
        keep(fit(x, y, trees, WHY, 30), folder / f"{site}.why.json")
        keep(model, folder / f"{site}.json")
        days = (times[-1] - times[0]) / 86400
        print(f"{site}: {days:.0f} days. In the last quarter the trees were off by {lost[1]:.2f} kW, and 'as it is now' by {lost[0]:.2f}. " + ("The model has the trees" if trees else "The model is 'as it is now', with the margins of this site" + (". Trees need four weeks" if days < 27.7 else "")))
    sys.exit(code)


if __name__ == "__main__": main()
