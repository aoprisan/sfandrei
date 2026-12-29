# Changelog

## Unreleased

- For Blood 0.0.26. kvisl and leikari are taken from commits, because they have no release for it yet.
- **May break:** Blood's `kv` rejects table files that 0.0.25 wrote. Before you upgrade, let `act` finish what is open, and start with an empty journal.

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
