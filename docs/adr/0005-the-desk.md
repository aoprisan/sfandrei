# 0005: A desk for the control room

**Problem.** An approval over MQTT is a message without an answer. If `act` is away, if the run is over, or if a verdict is about an older doubt, the operator hears nothing and has to watch a topic to find out.

**Decision.** With `NATS_URL` there is a third son, `desk`. It takes questions and answers over NATS (vircolac), passes approvals and verdicts on over MQTT (skeyti), and replies to each: done, or why not. If there is no desk, NATS itself says at once that nobody is there. If either dies or hangs in the middle of a request, there is no reply. The operator sees that too, as a timeout, and can safely ask again: an answer names its run, and a verdict its doubt.

- **A son of its own.** The control room's server may be away for days. `desk` waits for it and beats, and neither `watch` nor `act` notices.
- **It decides nothing and remembers nothing.** What it knows comes from retained activations. It refuses what `act` would ignore in silence. `act` still checks everything itself, because the desk may be a moment behind.
- **`ok` means that the MQTT server has the answer**, not that `act` has acted on it. The next activation shows that.
- **The order to the battery does not go over NATS.** Core NATS loses what is on its way when a connection breaks, and "published" only means "queued". skeyti says whether an order arrived, did not, or nobody knows, and strigoi needs exactly that.
- **skeyti stays our MQTT client**, although vircolac has one as well. skeyti lets us confirm a message after its content is in the journal, and never sends an open order again without being told to.

**Checked by** `desk_tests.blood`, `tools/night.sh`, and `tools/storm.py`, where the operator speaks half over MQTT and half over NATS, and in the final calm only over NATS.
