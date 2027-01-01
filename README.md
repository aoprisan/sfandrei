# sfandrei

A sample application for Blood that needs eight libraries at once. It forecasts the electricity load of a few sites and calls a site's battery before its grid connection is full, and it goes on doing that while parts of it crash, trap and hang.

**Experimental.** Blood is early pre-alpha, and so are these packages. The models are trained on made-up data, and on real buildings they are worse than no model: a site needs one of its own. Do not use this to control real equipment.

The name: the night of *Sfântul Andrei*, 30 November, is when the strigoi walk in Romanian folklore. Here they do so on purpose.

| | What it does here |
|---|---|
| [skeyti](https://github.com/aoprisan/skeyti) | MQTT: the only way between the processes, the meters and the batteries |
| [kvisl](https://github.com/aoprisan/kvisl) | streams: an average for each meter, meters that fell silent, changes only |
| [leikari](https://github.com/aoprisan/leikari) | one supervised actor for each site |
| [transilvania](https://github.com/aoprisan/transilvania) | the forecast: how the load changes to the next hour, as a low, a middle and a high value |
| [strigoi](https://github.com/aoprisan/strigoi) | the activation: a journal of steps that outlives the process |
| [draculea](https://github.com/aoprisan/draculea) | a father that kills and restarts the processes |
| [vircolac](https://github.com/aoprisan/vircolac) | NATS: the control room asks, and gets an answer or knows that it got none; and a book of earlier runs |
| [pricolici](https://github.com/aoprisan/pricolici) | the waiting room at the desk: a crowd of questions gets a quick no, and an answer still gets in |

**[A picture book of the eight libraries](https://aoprisan.github.io/sfandrei/)** shows what each can do, how they fit together and where they overlap. It is one [file](docs/index.html) that needs nothing else, so it also works offline.

**[Watch the flow](https://aoprisan.github.io/sfandrei/demo/flow.html)** of a made-up plant in the browser, with nothing to install. `just show` starts a real one on your machine.

![The flow page: messages on their way between the meters, the three sons and a person](docs/flow.png)

## How it fits together

```text
sfandrei (father)                                           draculea
 │
 ├─ watch   MQTT ─▶ averages ─▶ an actor for ─▶ forecast ─▶ changes ─▶ MQTT
 │          skeyti  and silences  each site                   only
 │                  kvisl         leikari      transilvania   kvisl
 │
 ├─ act     need ─▶ reserve ─▶ approval? ─▶ discharge ─▶ delivered? ─▶ settle
 │                  strigoi, and skeyti for every arrow to the outside
 │
 └─ desk    question ◀─▶ how things stand,       only with NATS_URL
            vircolac,    or why not
            pricolici at the door
```

- **`watch` remembers nothing.** It may die at any time: a few seconds later it knows everything again.
- **`act` remembers everything**, on disk. It may die at any time as well: it goes on where it was.
- **`desk` decides nothing.** It passes answers on to `act`, and says so if that is not possible.
- **They only talk over MQTT**, so none can take another down with it.
- **A need has a name made from its site and its hour**, such as `north-499590`. However often it is said, it is one run.

## Topics

Under `andrei/`. Readings are plain numbers, the rest is JSON.

| | Topic | Payload |
|---|---|---|
| meters | `SITE/load`, `SITE/temperature`, `SITE/cloud` | `431.5` (kW), `4.5` (°C), `0.4` (0 to 1) |
| `watch` | `SITE/forecast` | `{"hour":18,"low":380,"mid":402,"high":431,"limit":400,"silent":[]}`; `{"silent":["load"]}` if there is none, because the load meter is silent |
| `watch` | `SITE/need` | `{"run":"north-499590","kw":31}`; `kw` is 0 if there is none |
| operator | `SITE/approval` | `{"run":"north-499590","yes":true,"by":"ana"}`; `by` may be left out |
| operator | `SITE/verdict` | `{"run":"north-499590","since":1798525200000000,"happened":true,"by":"ana"}`, for an order in doubt; `since` is the one in the activation |
| `act` | `SITE/activation` | `{"run":"north-499590","kw":31,"stage":"asking","ask":"Take 31 kW from the battery?","since":0,"by":""}`; `since` names an order in doubt, and is 0 otherwise; `by` is who said yes or no |
| `act` | `SITE/reservation` | `{"run":"north-499590","kw":31,"state":"held"}`, then `settled` or `released` |
| `act` | `SITE/discharge` | `{"run":"north-499590","kw":31}`: an order, at QoS 2 and never retained |
| battery | `SITE/battery` | `{"run":"north-499590","kw":31}`: what it did, retained |
| `watch` | `SITE/why` | the load of now, and what moved the forecast from there, in kW for each column: made with transilvania's `explain` |
| `act` | `SITE/chronicle` | the steps of the current run with their times, from strigoi's journal |
| `act` | `SITE/ledger` | what the battery has been through over all runs: a strigoi actor that lives on disk |
| `desk` | `SITE/restart` | `now`: `watch` starts the actor of this site over |
| each son | `watch`, `act`, `desk` | `online` or `offline`, the second one also when the program dies |
| each son | `vitals/watch`, `vitals/act`, `vitals/desk` | how it is: its life, how the last one ended, and what it has done |

## Requests

With `NATS_URL`, the control room can ask over NATS instead of watching topics. `desk` replies with, for example, `{"ok":false,"why":"nobody asks that now","now":{...}}`, where `now` is the activation. `ok` means that the MQTT server has the answer.

If there is no desk, NATS says so at once. If `desk` or the server dies or hangs in the middle of a request, there is no reply: in four storms of 10 minutes that was 41 of 1,731 requests. Then ask again. Saying the same answer twice does no harm.

| Subject | Payload |
|---|---|
| `andrei.SITE.ask` | anything |
| `andrei.SITE.approval.WHO`, `andrei.SITE.verdict.WHO` | the same as over MQTT, without `by` |
| `andrei.SITE.restart.WHO` | anything: starts the actor of the site over, if `watch` is there |
| `andrei.SITE.haunt.WHO` | `crash`, `trap`, `hang` or `stall`, only with `HAUNTED=1` |
| `andrei.SITE.activation` | not a request: each new activation, for whoever listens |

**WHO is the name of the login.** The server lets everybody use only their own, so the journal, the page and the desk's book can say who said yes ([ADR 0012](docs/adr/0012-who-said-yes.md)). `tools/operators.sh ana ben > room/nats.conf` makes the rules for ana and ben. Without WHO a request counts as well if the server lets it through, but nobody can say who it was.

If too many ask at once, `desk` sends some away without delay, and keeps a quarter of its places for answers ([ADR 0008](docs/adr/0008-the-waiting-room.md)). With JetStream on the server, it also keeps a book of how each run ended, for a month.

**`sfandrei panel ADDRESS SITE...` shows all of it as a page** for the browser on the same machine: the load of the last ten minutes, the forecast against the limit, what is asked, and the buttons to answer. Open the link that it prints. It looks over MQTT and answers over NATS, so it can do only what its two accounts may ([ADR 0007](docs/adr/0007-the-page.md)).

![The control room's page: two sites wait for an answer](docs/panel.png)

**Its second page, `/flow`, draws every message as a shape that travels** from its sender to whoever listens, over a map of the sites, the three sons and the libraries in them. It is there to look at and to work with: click on a part to see how it is, answer a question, or start an actor over ([ADR 0009](docs/adr/0009-the-flow.md)).

**The third one, `/whatif`, asks the model about other weather:** move the temperature and the clouds, and see in which of the next 24 hours a site could go over its limit, and whether its battery would do. Nothing of it is sent to anybody ([ADR 0011](docs/adr/0011-what-if.md)). `panel` needs the same `MODEL`, `BATTERY_KW` and `UTC_OFFSET` for that as the plant.

`sfandrei ask SITE [yes|no|happened|nothing]` does it from a shell, with `NATS_URL` in the environment. It asks first, so nobody has to copy the name of a run.

## Try it

```sh
just setup      # install Blood 0.0.28
just show       # the whole plant with its page; needs mosquitto and nats-server
just night      # needs curl, openssl, Python 3, mosquitto, its clients and nats-server
just storm      # the same, on Linux
```

`just show` starts both servers, pretend meters and batteries, sfandrei and the page, all on this machine and without passwords, and prints the links. It is haunted, so the page can crash, kill and hang things. Ctrl-C ends all of it.

Open the **Dreyri control room** at [localhost:18603](http://127.0.0.1:18603/) and paste the private control room link printed by `just show`. Each new tab needs the link. Sites shows live loads and battery questions. Flow lists messages newest first. What if runs a read-only 24-hour forecast. The original panel link still opens the animated pages on port 18602.

Select [Admin](http://127.0.0.1:18603/admin) to inspect Watch, Act and Desk. Message counts cover the recent flow retained by the panel. The charts keep up to 120 readings per tab. API timing includes decoding and is rounded down to whole milliseconds. Site recovery needs confirmation. Only haunted plants show fault injection on this page. The desk still decides which actions are allowed.

Select [Libraries](http://127.0.0.1:18603/admin/flows) to see the way of data through each of the eight libraries, with what goes in, what the library does with it and who gets the result. A shape moves for what was counted since the last look, at most six for each arrow, and the number next to it is exact and counts from when the tab opened. An arrow without a number shows a way that nobody counts, and stands still. With "reduce motion" the arrows light up instead. The game has the same page.

The [operator package](operator/) uses Dreyri 0.10.0 and requires no JavaScript build. Override the Dreyri port with `WEB_PORT` (default `PORT + 3`). To run against a separate panel, use `cd operator && blood pkg fetch && blood build consoleui.main -o /tmp/operator`, then `API_PORT=8080 WEB_PORT=18603 /tmp/operator`. Keep both services local. Run `blood test` in `operator/` for the UI tests.

`just night` tells the whole story in about ten seconds, plus the build, and checks every part of it:

1. The forecast crosses the limit, and two sites ask for their battery.
2. An actor crashes, the process traps, an actor hangs, and a stream hangs. Four deaths, and each time somebody else notices.
3. The operator says yes on the page, which shows itself to nobody without its key. The order goes out, and `act` hangs before it can write that down. Its next life does not guess: it finds the battery's report. The battery is told once.
4. The control room's NATS server dies and comes back, and only `desk` cares. Somebody who may only look tries to answer, and a stranger tries to look; both fail. Over MQTT a meter and a battery try to say yes, to give orders and to throw `act` out, all in vain. Then the operator says no at the other site over NATS, and the reservation is given back.
5. The broker is killed and forgets everything. It is told again.
6. The meters go silent. Without a load there is no forecast, and `watch` says so.
7. Somebody scribbles over the journal. `act` cannot go on, and the father says that this needs a person instead of trying again.

In between, 300 questions arrive at once, an admin starts an actor over, and the flow page is asked for what went by.

`just storm` has no story. For 45 seconds, or as many as you say, it kills, stops and haunts the sons, the father and both servers at random, and cuts the line between them, most often just when an order is on it. It plays the forecast, batteries that obey everything, and an operator who speaks MQTT or NATS. Then it gets calm, every activation has to come to its right end, and no battery may have been told twice. If it fails it prints its seed: `just storm 45 SEED` gives a similar storm.

By hand:

```sh
blood pkg fetch && blood build sfandrei.main -o sfandrei
mosquitto -p 1883 &
./sfandrei world 127.0.0.1:1883 north=430 east=300~25 &  # pretend meters and batteries; ~25 goes up and down
HOUR=12 WINDOW_MS=1000 ./sfandrei 127.0.0.1:1883 journal north east
mosquitto_sub -t 'andrei/+/activation' -v                  # in a second terminal
```

With a control room, too:

```sh
nats-server -a 127.0.0.1 -js &                             # -js for the book, which may be left out
NATS_URL=nats://127.0.0.1 HOUR=12 WINDOW_MS=1000 ./sfandrei 127.0.0.1:1883 journal north east
NATS_URL=nats://127.0.0.1 ./sfandrei panel 127.0.0.1:1883 north east   # in a second terminal, then open the link
NATS_URL=nats://127.0.0.1 ./sfandrei ask north yes                     # or in a third
```

That lets anybody on this machine decide. With TLS and accounts on both servers, where `viewer` may only look:

```sh
mkdir room && tools/certs.sh room                          # or certificates of your own
(umask 077; printf 'sfandrei:s1\npanel:p1\n' > room/passwords; echo world:w1 > room/sites)
mosquitto_passwd -U room/passwords; mosquitto_passwd -U room/sites
export NATS_CERT=room/cert.pem NATS_KEY=room/key.pem NATS_STORE=room/book DESK_PASSWORD=d1 ANA_PASSWORD=a1 BEN_PASSWORD=b1 VIEWER_PASSWORD=v1
tools/operators.sh ana ben > room/nats.conf               # everybody has a name
nats-server -c room/nats.conf -a 127.0.0.1 &
mosquitto -c tools/mosquitto.conf &
export NATS_CA=room/ca.pem MQTT_CA=room/ca.pem
MQTT_USER=world MQTT_PASSWORD=w1 ./sfandrei world mqtts://localhost:8884 north=430 east=300 &
export MQTT_USER=sfandrei MQTT_PASSWORD=s1 NATS_URL=tls://desk:d1@localhost
HOUR=12 WINDOW_MS=1000 ./sfandrei mqtts://localhost:8883 journal north east
NATS_CA=room/ca.pem NATS_URL=tls://ana:a1@localhost ./sfandrei ask north yes   # in a second terminal
```

The page then needs both logins:

```sh
export NATS_CA=room/ca.pem MQTT_CA=room/ca.pem MQTT_USER=panel MQTT_PASSWORD=p1
NATS_URL=tls://ana:a1@localhost ./sfandrei panel mqtts://localhost:8883 north east
```

sfandrei uses port 8883, and the meters and batteries use 8884, each with an account of its own. `tools/nats.conf`, `tools/mosquitto.acl` and `tools/sites.acl` say who may do what. Try them after every change: if the rules forbid an order, `act` says so, but much else is dropped without a word.

Settings come from the environment:

| | Default | |
|---|---|---|
| `LIMIT_KW`, `BATTERY_KW` | 400, 100 | what the grid connection may carry, and what a battery can give. `500,north=650` is 650 for north and 500 for all others |
| `WINDOW_MS`, `PATIENCE_MS` | 5000, 30000 | the window of an average, and the silence after which a meter counts as gone |
| `APPROVAL_MS`, `DELIVERY_MS` | 900000 | no answer by then is a no, no report by then is nothing delivered |
| `SILENCE_MS` | 5000 | how long a son may be silent before it is killed |
| `UTC_OFFSET`, `HOUR` | 0, none | hours ahead of UTC; pretend it is always this hour |
| `MODEL` | `model/change.json` | a model for the change to the next hour in kW, with the columns `next_hour`, `next_weekday`, `temperature` and `cloud` |
| `MODELS` | none | a folder with a model for each site, `SITE.json` and `SITE.why.json`; a site without one goes by `MODEL` |
| `MODEL_LOAD` | `model/load.json` | for `panel`: a model for the load, which `/whatif` asks; without it there is none if `MODEL` or `MODELS` is set |
| `MODEL_WHY` | `model/why.json` | a model for the middle of the change, which `SITE/why` explains; without it there is none if `MODEL` is set |
| `MQTT_USER`, `MQTT_PASSWORD` | none | a password needs an address with `mqtts://`, unless the server is on this machine |
| `MQTT_CA` | none | a file with the certificate authorities to trust, instead of this machine's |
| `NATS_URL` | none | the control room's server, such as `tls://user:password@host`; without it there is no `desk`. A password needs `tls://`, unless the server is on this machine |
| `NATS_CA` | none | a file with the certificate authorities to trust, instead of this machine's |
| `PANEL_PORT`, `UI` | 8080, `ui` | for `panel`: the port on 127.0.0.1, and the folder with the page |
| `RECORD_S` | 300 | for `record`: seconds for each line |
| `HAUNTED` | none | with `1`, `andrei/SITE/haunt` takes `crash`, `trap`, `hang` or `stall` (a stream hangs, and not an actor), the page has buttons for them, and `act` hangs after every order |

### A model for each site

The model that comes with sfandrei knows only made-up data. A real site needs one that learned from its own readings, and it starts with keeping them:

```sh
MQTT_USER=recorder MQTT_PASSWORD=... ./sfandrei record mqtts://localhost:8883 sites north east
```

After a week, and again every few weeks, make the models, with the `UTC_OFFSET` of the plant if it has one. Then start sfandrei with them:

```sh
pip install xgboost==3.5.0
python3 model/learn.py sites north east
MODELS=sites ./sfandrei mqtts://localhost:8883 journal north east
```

`learn.py` holds a quarter of the readings back and says how well it guessed them. If its trees do no better than "the next hour will be as it is now", the model says just that, with the margins of the site. On real buildings it took about three months until trees were clearly worth it. Readings from elsewhere, such as hourly ones of the grid's operator, will do too ([ADR 0015](docs/adr/0015-a-model-for-each-site.md)).

To look into the journal while `act` runs, use strigoi's sexton: `tend chronicle journal --run north-499590`. `act` holds the journal only for moments. Should the two meet, `act` starts over.

## What is checked

- 77 tests: the messages, what the pages show and to whom, where a password may go, what the desk passes on and what it refuses, who is let in when many ask, the rules of a site, every way an activation can go, the threads of `watch`, and the outbox over every interleaving of a small world.
- Both models against 100 answers each of XGBoost itself, to the last bit.
- `just night`: the whole program against a real Mosquitto and a real NATS server. CI runs it as well.
- `just storm`: 45 seconds in CI, an hour every night. Three faults came to light while it was written, and each has a test now: a verdict that came late settled the next doubt and had a battery told twice; nobody heard how a run ended if `act` died right then; and with some hundreds of old runs in the journal, `act` took so long to start that its father killed it every time. strigoi 0.5 can tell about all runs in one go, so that start is now about 130 times as fast.
- Three guarantees were taken out one at a time to see a test fail: the order as `.Once`, the beat that asks leikari first, and the report that settles a doubt. The storm fails too without the `.Once`, without the `since` of a verdict, without the last word of the next life, and with a desk that says "ok" but passes nothing on.
- pricolici's moving limit against fixed ones, in crowds that we made up: it serves as many questions as the best of them, and about eight times as many answers in time as that one when the MQTT server is slow ([ADR 0008](docs/adr/0008-the-waiting-room.md)).

## Limits

- **"Told once" is a promise of this program, not of the world.** The order goes out at QoS 2, and [skeyti names one case](https://github.com/aoprisan/skeyti#limits) that MQTT leaves open. A battery should still know its runs.
- **A person can be wrong.** If the verdict on a doubt is "it did not happen" and it did, the battery is told twice.
- **It is only as safe as the two servers are set up.** The samples in `tools/` have TLS and accounts, and [ADR 0006](docs/adr/0006-who-may-ask.md) says what is left: for example, a battery can lie about what it did.
- **TLS is Blood's own, and nobody has audited it.**
- **The model that comes with it is for trying out.** It has only seen made-up data, and on 360 real buildings it loses to "the next hour will be as this one" in 75% of them. Trained on the building itself the same way of forecasting wins in 98% ([ADR 0014](docs/adr/0014-the-forecast-on-real-buildings.md)). So [make one for each site](#a-model-for-each-site). Nobody has tried that on the readings of a real plant yet.
- **Without its load meter a site has no forecast**, so no battery is called, however high the load is. The page says so.
- **One activation at a time for each battery.** The next one waits.
- **A crowd of more than about 2,000 requests at once** overflows the mailbox in front of the waiting room, and those get no answer at all.
- **A damaged journal needs a person.** The program then ends with exit code 3 and leaves the journal as it was ([ADR 0010](docs/adr/0010-a-person.md)).
- **If one son dies too often, all go**, with exit code 1. Something outside, such as systemd, has to take it from there.
- **News over NATS can be missed.** Core NATS keeps nothing for whoever is away. They can ask.
- **The book is a convenience.** It can miss a run that ends while `desk` or its server is away. The journal does not.
- **`act` forgets an ended run after a day.** Whoever wants to keep the chronicle has to copy it.
- **Whoever has the link to the page can answer** with its login and its name until it ends, and so can every program of the same user.
- One thread for each site, so at most 20 sites.

## Development

`just ci` checks and tests. The design decisions are in [`docs/adr`](docs/adr), and what comes next is in the [roadmap](ROADMAP.md). `model/train.py` trains the three models again, `model/learn.py` makes one for a site, and `model/real.py` tries the forecast on real buildings.

## One more application

[taram](taram/README.md), on the same eight libraries, is a backend for open-world games: a map in regions, goods, payments, a market with a price history, wagers, quests and contests, with play money that is counted after every crash. `just show` in its folder starts it with a few pretend players.

A kitchen that timed the dishes of an order was the second one, and was retired after 0.15.0. What it taught is in [ADR 0013](docs/adr/0013-what-the-kitchen-taught.md).

## Licence

[MIT](LICENSE)
