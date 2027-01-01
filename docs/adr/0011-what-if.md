# 0011: What if it were colder?

**Problem.** The plant looks one hour ahead, in the weather that it measures. An operator would like to know in the morning whether a cold evening is a problem.

**Decision.** A third page, `/whatif`: two sliders for the weather, and the next 24 hours of a site against its limit.

- **The panel calculates it itself**, with a model for the load (`model/load.json`). Since 0.19.0 `watch` has another one, which only knows the change to the next hour (ADR 0014). No message goes out, no son hears of it, and nothing on the page can order anything.
- **It begins where the plant's forecast is.** The limit and the first hour come from the last forecast, and the model's error of now is kept for the whole day. So the middle of the first hour in the present weather is that of the forecast. Its band is wider, as for all other hours: this model knows days and not the next hour.
- **Only weather that the model has seen**, from -10 to 26 °C. Beyond that, trees answer as at the edge, and the page would look as if it knew.
- **If the three values of an hour contradict each other, they are put in order** (transilvania's `predict_sorted`). `watch` does not do that: it gives no forecast then.

**What is left.**

- The weather stays the same all day, and so does the model's error. The page says so. It is a question about the model and no forecast of the evening.
- `panel` takes `MODEL_LOAD`, `BATTERY_KW` and `UTC_OFFSET` from its own environment. If they differ from the plant's, so does the answer.
- Without a forecast there is no answer, and without a model file the page only says so.

**Checked by** `day_tests.blood`, `panel_tests.blood` and `tools/night.sh`.
