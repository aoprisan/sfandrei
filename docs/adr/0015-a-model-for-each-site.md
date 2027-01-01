# 0015: A model for each site

**Question.** The forecast is worth something only with a model that was trained on the site (ADR 0014). Where does that come from, and when is it good enough?

**Decision.**

- **`sfandrei record` keeps the readings**: one line for each site and five minutes, in `SITE.csv`. It is a program of its own with an account that can only listen. `watch` remembers nothing, and must not wait for a disk. If `record` is away, the plant goes on and there is a gap in the file.
- **`model/learn.py` makes the model**, when a person runs it. Python is needed there and nowhere else. The target is what the plant asks for: how far the mean of the next whole hour is from the load of now.
- **It holds the last quarter of the readings back, and uses trees only if they guess that better** than "the next hour will be as it is now", and not before there are four weeks. If not, the model is that guess, with the margins that the site had. `watch` sees no difference, and a later run may do better.
- **`MODELS=FOLDER` gives each site its own.** A site without a file goes by the one for all, and `watch` says so. A file that is there and broken is an error, and no reason to take the other one in silence.

**How many readings it takes.** [`model/real.py`](../../model/real.py) tried it on the 360 buildings of ADR 0014. Only the last weeks of 2016 were there to learn from, and all of 2017 judged. Loss against "as this hour", whose margins come from the whole year; below 1 is better.

| Readings | Trees | Trees win in | `learn.py`, as it decides | It wins in |
|---|---|---|---|---|
| 1 week | 1.05 | 38% | 1.03 | 12% |
| 2 weeks | 0.96 | 59% | 1.02 | 14% |
| 4 weeks | 0.89 | 78% | 0.98 | 60% |
| 8 weeks | 0.80 | 89% | 0.84 | 81% |
| 13 weeks | 0.75 | 95% | 0.75 | 91% |
| a year | 0.71 | 98% | 0.72 | 97% |

So it is careful: with two to eight weeks it gives something away, and in return it is never much worse than no model. For comparison, the model that comes with the program is at 1.13. **A week of readings is enough to replace that one, and three months are enough for a good one.** These readings ended in December, and a model that has seen no summer knows none. So run it again every few weeks.

**What it does not say.** The buildings have hourly means, and the plant sees five seconds. Nobody has tried it on the readings of a real plant, and the table does not say what a site's own last quarter will. `learn.py` prints that for each site.

**What was left out.** Nothing trains by itself: a model that changes at night without anybody looking would decide about batteries. A new one counts from the next start of `watch`. `/whatif` gets no model for a site, because on real buildings it was mostly worse than none ([ADR 0011](0011-what-if.md)). So with `MODELS` it is off unless `MODEL_LOAD` names one.
