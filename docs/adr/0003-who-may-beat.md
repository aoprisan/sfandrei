# 0003: Who may beat

**Problem.** draculea kills a son that does not beat. But the edge of `watch` is a thread of its own. If a site's actor hangs, the edge goes on turning and beating, and the process looks healthy with a dead site in it. leikari cannot help: it says itself that a handler that never returns cannot be ended.

**Rule.** The edge beats only while `Group.busy` names nobody who has been at one message for more than a second. leikari sees the hang and cannot end it, draculea can end it and does not see it. The missing beat carries the news from one to the other.

**The ladder.** A crash is leikari's. More than three crashes in ten seconds end the group, `watch` leaves with code 1, and it is draculea's. More than five deaths in a minute, and the father leaves with code 1.

**In `act`** the one thread does the work and beats, also while it waits for the server to take an order. Waits of strigoi that sleep, such as `sleep_until` and `haunt`, do not beat, so `act` uses neither.

**The streams** are not in the group, and until 0.19.0 nobody noticed if one hung. The site then went on with its last load for ever. Now each of the four shows it in its own way, and the edge does not beat then either:

- The averages and the silences have a pulse: each time they come for the next reading, or every 50 ms if there is none.
- The one that gives each reading to both of them fills up, so there is no room at the edge for the next reading. With few readings that takes a while.
- The one behind the actors fills up, too. Then the actors cannot get rid of their reports, and leikari calls them busy.

`watch` writes down who it was before it dies of it. The night hangs the averages on purpose, and so does the storm.

**What it cannot do.** It notices a thread that stands still, and not one that goes on and gives wrong numbers.
