# Changelog

## 0.3.0, 29 December 2026

For Blood 0.0.26. The program does the same as 0.2.0. **Read about the journal below before you upgrade.**

**What is new.**

- It needs Blood 0.0.26, and no longer compiles with 0.0.25.
- All seven libraries come from their releases for it: skeyti 0.3.1, kvisl 0.2.0, leikari 0.2.0, transilvania 0.3.1, strigoi 0.7.0, draculea 0.3.1 and vircolac 0.6.0. sfandrei uses nothing new from them.

**Coming from 0.2.0.**

- **A big journal is refused.** Blood's `kv` cannot read table files (`sst-*.sst`) that 0.0.25 wrote. A journal gets its first one after about 8 MB. `act` then says `Error.Corrupt`, the program ends with exit code 1, and the journal stays as it was, so 0.2.0 can go on with it.
- **How to replace such a journal:** let `act` finish what is open, stop sfandrei, wait for the next full hour, and then start with an empty folder. Within the same hour, an empty journal does not know that a run is over: `act` asks again, and with a second yes the battery is told twice.
- A journal without a table file needs nothing: what was settled stays settled, and an open question is asked again. 0.2.0 can also open it again afterwards.
- Topics, messages, logins and the page are as they were.

**How it was tested.** 44 tests; the scripted night; the page in Chromium; two storms of five minutes with logins on both servers: 191 orders, 140 doubts, and no battery was told twice; and a journal of 0.0.25 with 26 MB, which is refused and stays as it was.

**What is open.** Everything from 0.2.0 and 0.1.0, below.

## 0.2.0, 29 December 2026

The control room gets a page. It still needs Blood 0.0.25.

**What is new.**

- `sfandrei panel ADDRESS SITE...` shows the plant in the browser: the load of the last ten minutes, the forecast against the limit, how far each activation is, and buttons to approve, refuse and settle a doubt. It asks once more before it sends an answer, and it says so when it cannot see the plant.
- The page can do no more than its two accounts: it looks over MQTT and answers over NATS. It listens only on this machine and wants the key from the link that it prints ([ADR 0007](docs/adr/0007-the-page.md)).
- `sfandrei world` takes `north=430~15` for a load that goes up and down.
- vircolac 0.4.0 instead of 0.2.1, and Blood's own `http`. The other six libraries are as before.

**Coming from 0.1.0.**

- Topics, messages and the journal are as they were, and nothing changes for whoever does not use the page.
- With the sample `tools/mosquitto.acl`, the page needs the account `panel`: take the new file, and add a password with `mosquitto_passwd room/passwords panel`.
- `panel` reads its page from the folder `ui`, so keep that next to the program or name another one with `UI`.

**How it was tested.** 44 tests; the scripted night, which now approves through the page and tries it without the key; the page in Chromium, dark, light and on the width of a phone; and two storms of five minutes with logins on both servers: 218 orders, 118 doubts, and no battery was told twice. The storm does not use the page.

**What is open.**

- Everything from 0.1.0, below.
- Whoever has the link to the page can answer until it ends, and so can every program of the same user.
- The history on the page is in memory, so the chart begins again after a restart.

## 0.1.0, 29 December 2026

The first release. It needs Blood 0.0.25.

**What it does.** It forecasts the load of a few sites, asks an operator, and calls a battery before the grid connection is full, while parts of it crash, trap and hang. It needs all of skeyti 0.3.0, kvisl 0.1.0, leikari 0.1.0, transilvania 0.3.0, strigoi 0.6.0, draculea 0.3.0 and vircolac 0.2.1.

- `watch` forecasts, `act` keeps every activation in a journal on disk, and `desk` answers the control room over NATS. Their father kills and restarts them.
- An order that was cut off is not sent again. It is in doubt until the battery reports or a person decides.
- TLS and logins for both servers, with sample configurations in `tools/` that let only sfandrei approve and order.
- A [picture book](https://aoprisan.github.io/sfandrei/) of the seven libraries.

**How it was tested.** 36 tests, a scripted night, and a storm that kills, stops and cuts at random. The last four storms, 10 minutes each, had logins on both servers: 718 orders, 489 of them in doubt at some point, and no battery was told twice.

**What is open.**

- Do not control real equipment with it. Blood is pre-alpha, its TLS is unaudited, and the model has only seen made-up data.
- All operators share one login, so nobody can say later who approved.
- Nothing limits how much a meter or battery sends, and it can lie about itself.
- The formats of the messages and of the journal may change in any 0.x release.

More in the [limits](README.md#limits).
