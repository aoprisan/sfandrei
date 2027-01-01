#!/usr/bin/env python3
"""Could a model made from a site's own readings say what other weather would do? Tries it on real buildings. ADR 0011 says what came out.

    pip install xgboost==3.5.0 numpy pandas && python3 model/weather.py FOLDER [buildings=100]

The data and the choice of buildings are those of real.py. At four dates a model for the load learns from the weeks before, once with the weather
and once without. Both then tell the next 24 hours, twice a day for eight weeks, moved by how wrong they are at the start, as `/whatif` does it. The
weather is the one that came. What counts are the hours that were at least 5 degrees warmer or colder than that hour was in the week before, and not
outside of what the model had seen. It takes three minutes with 4 cores.
"""
import multiprocessing
import os
import pathlib
import sys

import numpy as np
import pandas as pd

import learn
import real

CUTS, WEEKS, DAY, WEEK = ["2016-10-01", "2017-01-01", "2017-04-01", "2017-07-01"], [4, 8, 13, 26, 52], 24, 168


def one(name):
    hours, load = LOADS.index, LOADS[name].to_numpy("f8")
    sky = WEATHER[name.split("_")[0]].reindex(hours)
    warm, rows = sky.airTemperature.to_numpy("f8"), []
    x = np.c_[hours.hour, hours.day_of_week, warm, sky.cloudCoverage.clip(0, 8) / 8].astype("f4")
    blind = x.copy()
    blind[:, 2:] = np.nan
    for cut in CUTS:
        now = hours.get_loc(pd.Timestamp(cut))
        for weeks in WEEKS:
            if now < weeks * WEEK: continue
            known = np.arange(now - weeks * WEEK, now)
            known = known[np.isfinite(load[known])]
            if len(known) < 0.8 * weeks * WEEK or np.isfinite(warm[known]).mean() < 0.8: continue
            least, most = np.nanquantile(warm[known], [0.02, 0.98])
            start = np.concatenate([np.arange(now + h, min(now + 8 * WEEK, len(hours)) - DAY, DAY) for h in (6, 18)])[:, None]
            then = start + np.arange(1, DAY + 1)
            usual = np.stack([warm[then - DAY * d] for d in range(1, 8)]).mean(0)
            good = np.isfinite(load[then]) & np.isfinite(load[start]) & (warm[then] >= least) & (warm[then] <= most) & (abs(warm[then] - usual) >= 5)
            if good.sum() <= 50: continue
            def told(x):
                mid = learn.guess(learn.fit(x[known], load[known], True, threads=1), x)[:, 1]
                return mid[then] - mid[start] + load[start]
            with_it, without = told(x), told(blind)
            off = [abs(load[then] - p)[good].mean() / load[known].mean() * 100 for p in (with_it, without)]
            # How much of what the model says about the weather is there: 1 is all of it.
            said, came = (with_it - without)[good], (load[then] - without)[good]
            rows.append({"weeks": weeks, "with the weather": off[0], "without": off[1], "better in %": (off[0] < off[1]) * 100, "true part": (said * came).sum() / max((said ** 2).sum(), 1e-9)})
    return rows


def main():
    global LOADS, WEATHER
    folder, many = pathlib.Path(sys.argv[1]), next((int(a[10:]) for a in sys.argv[2:] if a.startswith("buildings=")), 100)
    folder.mkdir(parents=True, exist_ok=True)
    LOADS, WEATHER = real.buildings(folder, "cleaned")
    names = np.random.default_rng(3).permutation(LOADS.columns)[:many]
    with multiprocessing.get_context("fork").Pool(os.cpu_count()) as pool: all = pd.DataFrame([x for rows in pool.imap_unordered(one, names) for x in rows])
    by = all.groupby("weeks")
    table = by[["with the weather", "without", "true part"]].median().round(2)
    table["better in %"], table["tries"] = by["better in %"].mean().round(0), by.size()
    print(f"{len(names)} buildings. Off by, in percent of the mean load, medians:\n\n{table.to_string()}")


if __name__ == "__main__": main()
