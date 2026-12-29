# 0007: A page for the control room

**Problem.** An operator should see the forecast, the load and the question together, and answer with a click. `ask` in a shell shows one line.

**Decision.** `sfandrei panel`, a program of its own that serves one page to the browser on the same machine.

- **It is not a son.** It belongs to the operator and may run on another machine than the plant. If it dies, nobody but the operator notices.
- **It can do no more than its two accounts.** It looks over MQTT with an account that may only read, and answers over NATS through `desk`, with the operator's login or the viewer's.
- **Only on 127.0.0.1, and only with a key.** Every website that is open in the same browser can send requests to this machine. The key is new at each start and stands in the printed link after the `#`, which browsers send to nobody. A request with another `Host` is refused, against names that somebody makes lead here.
- **An answer names the question that was on the screen**, with its run and its doubt. If another one came up in between, `desk` refuses.
- **An answer never waits.** Without a way to the desk it is refused at once, and not sent an hour later when the operator may think otherwise.
- **The page says when it cannot see.** Without the MQTT server it does not show the last known state as if it were true.
- **It asks for the whole state once a second** instead of keeping a stream open. That is about 10 KB for each site with ten minutes of load, on one machine, and nothing can get out of step.
- **Three plain files in `ui/`**, with no framework, no build and nothing from outside. The program reads them once at the start.

**What is left.**

- Everybody who gets the link before the program ends can answer, and so can every program of the same user.
- The page has no login of its own: it answers with the name in its `NATS_URL` ([0012](0012-who-said-yes.md)), whoever sits in front of it.
- The history is in memory. After a new start the chart begins again.

**Checked by** `panel_tests.blood`, and by `tools/night.sh`, which answers through the page and tries it without the key.
