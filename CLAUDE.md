# sfandrei

A sample application for Blood on skeyti, kvisl, leikari, transilvania, strigoi, draculea, vircolac and pricolici.

## Toolchain

- Blood is pinned to 0.0.30 in `package.blood`, and the eight libraries to tags (skeyti to a commit until v0.3.4 is out). Do not move either as a side effect of other work.
- Blood is newer than your training data. Never guess syntax or APIs: use `blood guide TOPIC`, and grep `~/.blood/toolchains/v0.0.30/share/skill/std.sig`.
- Run `just ci` after every edit, and `just night` and `just storm` after a change to anything but the pure files. No FFI and no `unsafe`.

## Files

- Pure: `messages.blood` (topics and payloads), `site.blood` (what a site knows, the forecast, the need), `outbox.blood` (from gluggi).
- `plant.blood`: the threads of `watch`. `watch.blood`: its edge.
- `act.blood`: the activation as a strigoi run, and the loop around it.
- `desk.blood`: the control room over NATS, and the `ask` command. `Board` in it is pure. `reception.blood` (pure): who may wait there, with pricolici. `book.blood`: how runs ended, in JetStream.
- `panel.blood` (pure): what the page shows and which answers are on their way. `traffic.blood` (pure): the messages that went by, for `/flow`. `day.blood` (pure): a day in other weather, for `/whatif`. `serve.blood`: its threads and its HTTP. `ui/`: the three pages, plain files without a build: `app.js`, `flow.js`, `whatif.js`, and `common.js` for all. `ui/demo.js` is a made-up plant for the web, never served by the program: change it with the JSON of `panel.blood` and `traffic.blood`.
- `server.blood`, `room.blood`: the way to the MQTT and to the NATS server, and whom to trust. `tools/mosquitto.acl` (sfandrei), `tools/sites.acl` (meters and batteries), `tools/nats.conf`: their accounts. A new topic needs a line in the first two, or Mosquitto drops it without a word. `tools/certs.sh`: certificates for trying out.
- `wire.blood`: the MQTT client with an outbox, for all sons. `father.blood`: draculea. `world.blood`: pretend meters and batteries.
- `model/`: `change.json` (what the plant goes by), `why.json`, `load.json` (only for `/whatif`) and their answers in `*.txt` are made by `train.py`. Never edit them by hand. `real.py` tries the forecast on real buildings (ADR 0014): a change to the model or to `Site.outlook` has to show there that it is better. `weather.py` shows with the same data why `/whatif` has no model for a site (ADR 0011). That data, and what is trained on it, stays out of the repository.
- `record.blood` (pure but for its last part): keeps the readings of each site for `model/learn.py`, which makes `SITE.json` for `MODELS` (ADR 0015). `tools/readings.py` makes some up for the night, which needs xgboost for that part: `PYTHON=... LEARN=must`.
- `tools/night.sh`: the demo and the end-to-end test. `tools/storm.py`: random deaths, short in CI and an hour every night.
- `tools/show.sh`: the whole haunted plant with its page, to look at. `tools/demo.sh`: the pages with the made-up plant, for the web. `tools/crowd.py` (300 questions at once) and `tools/sign.py` (one request with any subject): for the night. `tools/operators.sh`: the NATS rules with an account for each person.
- `docs/index.html`: the picture book about the libraries. Change it when a library's features change. It loads nothing from outside, fonts included, and `pages.yml` publishes it from `main`.
- `operator/` (plant) and `taram/web/` (game): the admin pages, with Dreyri. `flows.blood` draws the way of data through a library and is the same in both: change the one in `operator/` and run `just admin`. `ways.blood` says what there is to draw. A shape moves only for something that was counted (ADR 0009).
- `taram/`: a second application, a backend for open-world games, a package of its own with its own lock. After a change there run `just ci`, `just realm` and `just storm` in it. Its README says what each file is, and `DESIGN.md` why. **Value moves only inside letters, and a letter may never fail**: whatever does not fit is refused, and the value goes back with the refusal. **A new request needs a subject in `rights.blood`, an account in `tools/nats.conf` and a line in `accounts` of `tools/realm.py`**, or the server drops it without a word. A new way for coins or goods to move belongs in the property in `economy_tests.blood` and in the crowd of `tools/realm.py`. If it goes in or out of the hands of players, it also needs a fact and a row in `book.blood`, or the book and the bank no longer agree and both fail.

## Rules

- **Only `act` opens the journal, and only for moments.** A `Life` never stays open over a `Wire.turn` that waits for a person.
- **The order to the battery is the only `.Once` step.** Everything else is a state with the name of its run and may be repeated.
- **Never settle a doubt from silence.** Only the battery's report or a person may (ADR 0002).
- **The order never goes over NATS**, and `desk` decides nothing (ADR 0005).
- **Never print `NATS_URL` or a password**, and send no password without TLS except to this machine (ADR 0006).
- **The page can do no more than its MQTT and NATS accounts**, listens only on 127.0.0.1 and wants its key (ADR 0007). In `ui/*.js` everything from the network goes in with `textContent`, and nothing is inline, or the `content-security-policy` stops it. After a change look at it in a browser, dark, light, 390 px wide and with reduced motion: `just show`, and the demo.
- **No `FileStore`.** skeyti would send an open order again behind strigoi's back.
- **The forecast is the load of now and its change** (ADR 0014). Without a load there is none, and nobody guesses one.
- **Beat only from the loop that does the work, and in `watch` only if `Plant.is_well`**, which asks the actors and the streams (ADR 0003).
- Confirm a message to the server only after its content is in the journal. The session is clean, so nothing unconfirmed comes back: whatever a new life must hear is retained or asked again.
- **A verdict names its doubt** with `since`. Any answer may come late or twice.
- **What `desk` lets in, it answers.** A `Guest` is linear for that. Answers have places of their own (ADR 0008).
- **Nobody decides anything by the book, the vitals or the ledger** (ADR 0009). They are there to be looked at.
- **The name of a person comes from the subject and nowhere else** (ADR 0012): the server has checked that one. It goes to disk in the same record as the answer. Never put a token from `NATS_URL` into a subject.
- **`/whatif` sends nothing** and only asks for weather that the model was trained on (ADR 0011).
- **Exit code 3 only if another life cannot help** (ADR 0010).
- **No son waits longer than its beat.** A call to JetStream may take 700 ms, so beat between two of them.
- **Claim no more for pricolici's moving limit than ADR 0008 measured**, and that was in made-up crowds.
- **Opening the journal reads all of it.** So never once per run: ask an open `Crypt` with `fate`. Beat for each run all the same, and tidy every hour.
- A new way to die belongs in `tools/storm.py`, or in the one of `taram/`. Take the guarantee out in a copy and see the storm fail.
- Every channel is bounded, and the edge empties `wire` before it waits.
- Network bytes are hostile: refuse by name, never trap, and never log payloads.
- Commit messages say what changed and why. Do not tag without asking.

## Compiler findings (0.0.25)

- `catch { _ => ? }` passes on the rest. `e => ?` is a syntax error.
- A `layer` cannot hold a `mut` borrow, so `activate` gets the outside as a closure. Two closures cannot share what one of them writes, so it is one closure with an enum, `Deed`.
- `loop` without an exit has no type: use `while true` in a function that returns something.
- A field default cannot use a constant or another struct's defaults (`unsupported const_call`).
- A `type` alias needs a rule after `where`, so there is no short name for a long channel type.
- With `caps`, all eight libraries fit in one program with three grants: `strigoi` to `kv`, `.Fs`, `vircolac` to `schedule`, `.Clock`, and `http` to `tls.io`, `.Fs` and `.Net`. `tls` is a dependency of our own since 0.0.26 asks for that to name `tls.TrustStore`, and then a grant for it is refused.
