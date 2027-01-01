# 0014: The forecast on real buildings

**Question.** The model had only seen data that `train.py` made up, and the plant called batteries by it. Was the forecast worth anything?

**How it was tried.** [`model/real.py`](../../model/real.py) takes the [Building Data Genome Project 2](https://doi.org/10.1038/s41597-020-00712-x): hourly loads and weather of real buildings in 2016 and 2017. All 360 with a mean of 100 to 1000 kW and hardly a gap took part, from 12 places. Each way to guess learned from a building's 2016 and was judged by its 2017, for the next hour. The limit is what a building exceeded in 2% of the hours of 2016, and a battery is called when the high end is 5 kW above it, as in `site.blood`.

| | Middle off by | Loss | Above the high end (should be 10%) | Hours over the limit that it found | Calls that were right |
|---|---|---|---|---|---|
| the model of this repository at the time, scaled to the building | 5.5% | 1.89 | 6.9% | 91% | 34% |
| the same way, trained on the building | 3.7% | 1.79 | 1.5% | 96% | 31% |
| as this hour | 4.4% | 1.60 | 9.7% | 88% | 54% |
| this hour and last week's change | 3.6% | 1.29 | 9.6% | 88% | 56% |
| **a model for the change** | 3.2% | 1.10 | 9.3% | 88% | 65% |
| the same, and it knows the past | 2.9% | 1.00 | 8.9% | 86% | 72% |

Percent of the mean load, medians over buildings; the last two columns are sums. The loss is the pinball loss of the three numbers together, and less is better.

**Answer.**

- **As it was, no.** It lost to "the next hour will be as this one" in 81% of the buildings. Its loss is 1.20 times as high (1.14 to 1.24, with whole places drawn again).
- **Real data alone does not help.** Trained on the building itself its middle gets better, but its loss does not: 1.05 times (0.98 to 1.17). Two of three calls would be for nothing.
- **The fault is in how we used the model.** It learned the load, with a band as wide as all days are different. Then `Site.outlook` shifted that by today's error, which takes most of the difference away, and the band stayed as wide as before. It was some three times as wide as it has to be.
- **A model that learns the change to the next hour is better in 98% of the buildings**: 0.71 times the loss (0.66 to 0.78), with the same four columns, the same library and the same settings. It makes fewer than half as many calls as the same model used our way, and finds 88% of the hours in place of 96%. Most of those 96% come from calling so often.
- With the load now and the changes of yesterday and last week it gets better once more, by 8%. That needs a memory of a week for each site.

With the readings as the meters gave them, 435 buildings in 15 places, the order is the same: 1.20, 1.12, 0.76 and 0.66 times.

**What it does not say.** These are hourly means, and the plant looks at the last seconds and would have to hold the whole hour. The buildings are offices, schools and the like in North America and Europe, and no factories. Nothing was tuned, so a better model may exist. And what a call for nothing costs against an hour over the limit is for the owner of a site to say.

**Decision.** Since 0.19.0 the plant goes by a model for the change.

- **The forecast is the load of now and what the model adds to it**, low, middle and high. `SITE/why` begins with the load of now, too.
- **Without a load there is no forecast.** There is nothing to add the change to, and a guess from the hour and the weather alone would have to be better than the model for the load is, which was not enough even with a load. Nobody measured such a guess. `watch` says `{"silent":["load"]}` in its place, and a need stands until its hour is over. A new life says nothing at all until its meters had time to speak, or it would wipe out the last good forecast.
- **The two kinds of models have columns with different names.** A model for the load would fit otherwise, and the plant would add a load to a load. So `watch` refuses a `MODEL` from before 0.19.0.
- **`/whatif` keeps the model for the load.** "What if it were colder all day?" is a question about the load, and a change does not know it.
- **The data stays outside**, because it is CC BY-SA 4.0, and so does everything trained on it. So the model that comes with the program still knows only made-up data. It was measured, too:

| | Middle off by | Loss | Above the high end | Hours found | Right calls | Against "as this hour" |
|---|---|---|---|---|---|---|
| our model before | 5.5% | 1.89 | 6.9% | 91% | 34% | 1.20 (1.14 to 1.24) |
| our model now | 5.5% | 1.79 | 16.9% | 83% | 59% | 1.13 (1.08 to 1.25) |
| our way now, trained on the building | 3.2% | 1.10 | 9.3% | 88% | 65% | 0.71 (0.66 to 0.78) |

**So the new way is worth something only with a model for the site.** Ours thinks that every building has its peak at noon, and is still worse than no model in 75% of them. With the readings as the meters gave them it is 1.15 times (1.09 to 1.26), and worse in 77%.
