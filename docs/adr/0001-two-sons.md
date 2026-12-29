# 0001: Two sons that only talk over MQTT

**Problem.** Forecasting is stateless and has many threads. Acting must never forget, and has one journal that one process can open. In one process, a trap in a forecast would cut off an order to a battery.

**Rule.** `watch` and `act` are two processes with one father. They exchange retained states over MQTT and nothing else. draculea owns their standard input and output anyway.

**One-for-one.** Each son has a `reign` of its own. Under rest-for-one, every crash of `watch` would end `act` too, which is what the split is there to prevent.

**A need is a name, not an event.** `watch` says `north-499590 needs 31 kW`, made from the site and the hour. A new life of `watch` says the same, and a new life of `act` hears it again. The journal knows the run by that name, so it happens once.

**If one is exiled, both go.** Half of this program looks like all of it from outside.
