# 0003: Who may beat

**Problem.** draculea kills a son that does not beat. But the edge of `watch` is a thread of its own. If a site's actor hangs, the edge goes on turning and beating, and the process looks healthy with a dead site in it. leikari cannot help: it says itself that a handler that never returns cannot be ended.

**Rule.** The edge beats only while `Group.busy` names nobody who has been at one message for more than a second. leikari sees the hang and cannot end it, draculea can end it and does not see it. The missing beat carries the news from one to the other.

**The ladder.** A crash is leikari's. More than three crashes in ten seconds end the group, `watch` leaves with code 1, and it is draculea's. More than five deaths in a minute, and the father leaves with code 1.

**In `act`** the one thread does the work and beats, also while it waits for the server to take an order. Waits of strigoi that sleep, such as `sleep_until` and `haunt`, do not beat, so `act` uses neither.

**What it cannot do.** A stream of kvisl that hangs is not in the group, and nobody notices.
