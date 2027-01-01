#!/usr/bin/env python3
"""Is the forecast worth anything? Tries it on real buildings, against guesses that need no model. ADR 0014 says what came out.

    pip install xgboost==3.5.0 numpy pandas && python3 model/real.py FOLDER [raw] [weeks=13]

It puts 190 MB into FOLDER: two years of hourly loads and the weather of the Building Data Genome Project 2 (Miller et al., Scientific Data 7,
368, 2020, https://doi.org/10.1038/s41597-020-00712-x), which is CC BY-SA 4.0 and so stays out of this repository. `raw` takes the readings as
the meters gave them, and `weeks` only learns from so many at the end of 2016, for the ways with a model. It takes a minute or two with 4 cores.

Everything learns from 2016 and is judged by 2017. All numbers are for the next hour, in percent of a building's mean load.
"""
import hashlib
import multiprocessing
import os
import pathlib
import sys
import urllib.request

import numpy as np
import pandas as pd
import xgboost as xgb

import learn as trainer

SOURCE = "https://media.githubusercontent.com/media/buds-lab/building-data-genome-project-2/master/data/"
FILES = {
    "weather": ("weather/weather.csv", "a8189f1c6acdf3b9933a9e6354b8e7c1278cd56a7075929623a17565d44f04bd"),
    "cleaned": ("meters/cleaned/electricity_cleaned.csv", "b6ffc9b4dfcefe5c753594730a08ae822b0d50fec6815abb8f185591e6c630a3"),
    "raw": ("meters/raw/electricity.csv", "039d909d8981e2d69eaeb366144e6ab7e84fa5e7e216aee42bddd95384a66418"),
}
QUANTILES = np.array([0.1, 0.5, 0.9])
# As in train.py.
PARAMS = {"max_depth": 5, "eta": 0.15, "seed": 0, "objective": "reg:quantileerror", "quantile_alpha": QUANTILES.tolist(), "nthread": 1}
LEAST_KW = 5


def fetch(folder, what):
    path, want = FILES[what]
    file = folder / pathlib.Path(path).name
    if not file.exists(): urllib.request.urlretrieve(SOURCE + path, file)
    with open(file, "rb") as f: got = hashlib.file_digest(f, "sha256").hexdigest()
    assert got == want, f"{file} is not the file that was measured"
    return file


def buildings(folder, which):
    """Their loads, and the weather by place."""
    sky = pd.read_csv(fetch(folder, "weather"), parse_dates=["timestamp"])
    loads = pd.read_csv(fetch(folder, which), index_col=0, parse_dates=True).asfreq("h")
    # Sites about as large as ours, with hardly a gap. Nothing else was chosen, and this was chosen before any result.
    there = loads.notna().groupby(loads.index.year).mean().min()
    return loads.loc[:, loads.mean().between(100, 1000) & (there >= 0.95)], {place: x.drop_duplicates("timestamp").set_index("timestamp") for place, x in sky.groupby("site_id")}


def learn(x, y): return xgb.train(PARAMS, xgb.DMatrix(x, y), 60)
def ask(model, x): return model.predict(xgb.DMatrix(x))


def one(name):
    """Every way to guess, for one building."""
    place = name.split("_")[0]
    hours, load, sky = LOADS.index, LOADS[name].to_numpy("f8"), WEATHER[place].reindex(LOADS.index)
    def ago(k): return np.r_[np.full(k, np.nan), load[:-k]]
    then = np.r_[load[1:], np.nan]
    def columns(at): return np.c_[at.hour, at.day_of_week, sky.airTemperature, sky.cloudCoverage.clip(0, 8) / 8].astype("f4")
    now, later = columns(hours), columns(hours + pd.Timedelta(hours=1))
    # What the next hour brought yesterday and a week ago.
    day, week = ago(23) - ago(24), ago(167) - ago(168)
    good = np.isfinite(load + then + day + week)
    old, new = good & (hours.year == 2016), good & (hours.year == 2017)
    old[np.nonzero(hours.year == 2016)[0][-1]] = False
    mean, limit = load[old].mean(), np.quantile(load[old], 0.98)
    dice = np.random.default_rng(1)
    known = old & (hours >= hours[old][-1] - pd.Timedelta(weeks=WEEKS))
    def hide(x): return np.where(dice.random(x.shape) < 0.05, np.nan, x).astype("f4")

    said = {}
    # As the program did it before 0.19.0: a model for the load, moved by how wrong it is about this hour.
    def moved(model, k): return ask(model, later[new]) * k + (load[new] - ask(model, now[new])[:, 1] * k)[:, None]
    def ours(file):
        m = xgb.Booster(model_file=HERE / file)
        m.feature_names = None
        m.set_param({"nthread": 1})
        return m
    said["before 0.19.0, our model, scaled"] = moved(ours("load.json"), mean / 300)
    said["before 0.19.0, trained on it"] = moved(learn(hide(now[known]), load[known]), 1)
    for what, guess in {"as this hour": load, "as yesterday": ago(23), "as a week ago": ago(167), "this hour + yesterday's change": load + day, "this hour + last week's change": load + week}.items():
        band = np.quantile((then - guess)[old], QUANTILES)
        band[1] = 0
        said[what] = guess[new][:, None] + band
    # As the program does it: the load, and a model for its change.
    said["our model, scaled"] = load[new][:, None] + ask(ours("change.json"), later[new]) * mean / 300
    said["our way, trained on it"] = load[new][:, None] + ask(learn(hide(later[known]), (then - load)[known]), later[new])
    seconds = hours.to_numpy("datetime64[s]").astype("i8")
    model, _, _ = trainer.learn(seconds[known], later[known], (then - load)[known], 1)
    said["model/learn.py, as it decides"] = load[new][:, None] + trainer.guess(model, later[new])
    past = (np.c_[load, day, week] / mean).astype("f4")
    said["the same, and it knows the past"] = load[new][:, None] + ask(learn(np.c_[hide(later[known]), past[known]], (then - load)[known]), np.c_[later, past][new])

    came = then[new]
    rows = []
    for what, band in said.items():
        off = came[:, None] - band
        call, over = band[:, 2] - limit >= LEAST_KW, came > limit
        rows.append({
            "building": name, "place": place, "way": what, "middle off by": abs(off[:, 1]).mean() / mean * 100,
            "loss": np.maximum(QUANTILES * off, (QUANTILES - 1) * off).mean() / mean * 100,
            "above high": (off[:, 2] > 0).mean() * 100, "width": (band[:, 2] - band[:, 0]).mean() / mean * 100,
            "over": over.sum(), "found": (over & call).sum(), "calls": call.sum(),
        })
    return rows


def main():
    global LOADS, WEATHER, HERE, WEEKS
    WEEKS = next((int(a[6:]) for a in sys.argv[2:] if a.startswith("weeks=")), 53)
    HERE = pathlib.Path(__file__).resolve().parent
    folder = pathlib.Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    LOADS, WEATHER = buildings(folder, "raw" if "raw" in sys.argv[2:] else "cleaned")
    with multiprocessing.get_context("fork").Pool(os.cpu_count()) as pool: all = pd.DataFrame([x for rows in pool.imap_unordered(one, LOADS.columns) for x in rows])

    ways = all.groupby("way", sort=False)
    table = ways[["middle off by", "loss", "above high", "width"]].median().round(2)
    sums = ways[["over", "found", "calls"]].sum()
    table["found"], table["calls"] = (sums.found / sums.over * 100).round(1), sums.calls
    table["right calls"] = (sums.found / sums.calls * 100).round(1)
    loss = all.pivot(index="building", columns="way", values="loss")
    places, dice = loss.index.str.split("_").str[0].to_numpy(), np.random.default_rng(0)
    print(f"{len(loss)} buildings in {len(set(places))} places. Medians over buildings; found, calls and right calls are sums.\n\n{table.to_string()}\n")
    print("Loss against 'as this hour'; below 1 is better. In brackets 95%, with whole places drawn again.")
    for what in table.index:
        ratio = (loss[what] / loss["as this hour"]).to_numpy()
        by = [ratio[places == p] for p in sorted(set(places))]
        drawn = [np.median(np.concatenate([by[i] for i in dice.integers(0, len(by), len(by))])) for _ in range(1000)]
        print(f"  {what:34} {np.median(ratio):.2f} ({np.quantile(drawn, 0.025):.2f} to {np.quantile(drawn, 0.975):.2f}), better in {(ratio < 1).mean() * 100:.0f}% of the buildings")


if __name__ == "__main__": main()
