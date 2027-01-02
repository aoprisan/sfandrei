# Roadmap

Written on 31 December 2026, at 0.15.0. It says where the three applications stand, what comes next and in which order, and what we leave alone. Nothing here is promised, and each step says when it is done. Steps 1 to 9 are in 0.16.0.

## In short

1. **Retire usturoi.** It has answered its questions, and it cost 30% of each CI run. *Done on 31 December.*
2. **Make taram's bank safe to run for long.** Its folder grew to 5.4 GB in 200,000 commands, and nearly all of that was garbage. *Done.* Before the repair come a nightly storm, to prove it, and a backup, because the repair is the first thing that deletes from the bank's folder.
3. **Then the rest of taram**: accounts for programs, keys, throughput, and only after those new features.
4. **Keep sfandrei as it is**, the reference for all eight libraries, with small repairs.

## Where things stand

All suites ran on 31 December on one machine with 4 cores, at 0.15.0, and all passed:

| | Tests | With real servers | Lines | State |
|---|---:|---|---:|---|
| **sfandrei**, the plant | 65 | `night`; `storm` for 45 s: 13 orders, none told twice | 10,000 | Does what it set out to do. Since 0.5.0 only versions and a few lines of `book.blood` changed |
| **taram**, the game | 65 | `realm`, `load` | 9,600 | Grows: six releases with something new on 30 December. Has the only fault that stops real use |
| **usturoi**, the kitchen | 25 | `orders`, `trials` | 7,300 | Finished. No new behaviour since 0.6.0 |
| Admin pages, `operator/` and `taram/web/` | 17 | none | 1,500 and part of taram | New in 0.15.0 |

- **CI is green, and mostly stays so**: 5 of 161 runs failed. One was the night, one the storm, and three were usturoi's step.
- **All of this is three days old.** The first commit is from 29 December, so "finished" and "stable" rest on very little.
- **The hourly storm has run on its schedule once**, and passed. There is nothing like it for taram.
- **Versions**: Blood 0.0.28 and seven libraries are the newest. vircolac is at 0.16.1, and 0.16.5 is out.
- **The plant's root package is not lint-clean**: `blood lint` gives 33 warnings there and fails. The other packages run it in CI, the root does not.

### The fault: the bank never gives disk back

The README of taram said 3 to 7 KB for each command, measured over a few seconds. Over a longer time it is far more. 500 players, 32 commands at once, a release build:

| Commands | Folder | A new life opens after |
|---:|---:|---:|
| 6,700 | 31 MB | 0.15 s |
| 26,900 | 433 MB | 0.50 s |
| 103,400 | 2,584 MB | 0.25 s |
| 202,900 | 5,433 MB | 0.30 s |

The first commands cost less than 5 KB each, and from about 25,000 on each adds some 28 KB. At 20 commands a second that would be nearly 50 GB a day. It is one run with one mix of commands, so take it as a size and not as a forecast.

- **Why**: `kv` puts values of 1 KB and more into blob files. A wallet with its receipts or an order book is that big, and is written anew with each command. The old copies are only given back by `KvDb.blob_gc`, and strigoi never calls it.
- **Collecting works.** On a copy of a folder with 8.2 GB of blobs, 20 MB were alive. `blob_gc(50)` and a compaction took 2.4 seconds together and left 16 MB. The bank opened that folder, and the audit was right to the coin. That was with the bank stopped: nobody has tried it in an open `Crypt`, which keeps marks of its own about the log.
- **Starting is no problem**, whatever the size: at most half a second.

## Should usturoi go?

**What speaks for keeping it**

- It is the only one that uses skeyti's Sparkplug, strigoi's `Heart`, child runs and offered answers, kvisl's hopping windows, LightGBM with categories, and pricolici's Gradient.
- It is the only example of many long runs in one process, and of workers that share a stream.
- Its trials changed the design, and taram's gate leans on one of the results.

**What of that holds**

- *The libraries need it as a test*: no. Sparkplug, `Heart`, answers, hopping windows, categories and Gradient all have tests in the libraries themselves.
- *It teaches something*: yes, and that is in its README and not in the program. What was learnt can be kept without the code.
- *It might be needed again*: the tag `v0.15.0` keeps all of it, and it builds from there with pinned versions.

**What speaks against it**

- 158 of 523 seconds of a CI run, and 3 of the 5 runs that failed. All three look like faults of the trial scripts and not of the kitchen: a port given out twice, a confirmation that got lost, and a trial that counts on fixed pauses. The last one is still like that.
- 18 commits have touched it since its last feature. In its Blood code they changed the versions and two lines.
- Every new Blood and every library release has to be tried in three applications instead of two.
- Leaving it in the tree without CI would let it rot at the next Blood, and a repository of its own would need the same care.
- What it still lacks, such as keys for the apps at the door, is work that taram needs more.

**So: retire it.** The one real loss is an example of Sparkplug in an application. If somebody misses that, the plant's batteries are a better home for it than a kitchen.

## Now

**1. Retire usturoi.** *Done on 31 December, after 0.15.0*: what it found is in [ADR 0013](docs/adr/0013-what-the-kitchen-taught.md). It depended on nothing else and makes every later CI run shorter.
- Keep what it found: move "What they changed in the plan" and the table about full stations into an ADR, with a link to the tag `v0.15.0`.
- Remove `usturoi/`, its step in `ci.yml`, and the kitchen in `operator/`: `kitchen.blood`, the `Mode` and `Kitchen` messages, `kitchen_ways`, `SERVICE=usturoi`, and their tests.
- Correct the texts that name it: README, `CLAUDE.md`, `AGENTS.md`, the comment on `just admin`, and taram's README and `DESIGN.md`.
- *Done when* `git grep -i usturoi` finds only the changelog, the ADR and this file, CI is green and more than two minutes shorter, and `just show` still opens the plant's admin pages.

**2. A storm for taram**
- An hour of random deaths every night, as the plant has, and a short one in CI. After each death the audit, and at the end a limit on the size of the folder. `just realm` kills only by its script, and is too short to see a disk fill up.
- *Written on 31 December*, as `taram/tools/storm.py`: 45 seconds in CI and an hour every night. A realm of ten minutes and 54,000 commands left 318 MB. Its first scheduled night comes once it is on `main`.
- *Done when* it runs on its schedule, the audit is right after each death, and it warns that the folder is too big. Step 4 turns that warning into a failure.

**3. Backup and restore of the bank**, while it runs. *Done on 31 December.*
- It needed nothing from strigoi: the bank copies its folder itself between two commands, and links the large files. `just realm` takes a backup under load and goes back to it, and the storm opens one from the middle of it.
- *Done when* a copy taken under load opens elsewhere with the right audit, and the README says how to go back to one.

**4. The bank's disk.** *Done, with strigoi 0.7.3.*
- *The cheap way was enough.* With blobs turned off and nothing else, 200,000 commands left 18 MB, and never more than 44.
- **First try the cheap way**: `kv` takes a `blob_threshold`, and strigoi opens it with the default of 1 KB. With a higher one the states stay in the tables, which `kv` compacts by itself. Nobody has tried what that does to size and speed.
- **If that is not enough**, strigoi gets a way to collect garbage in an open `Crypt`, and the bank and the quests call it when they tidy. By size as well as by the hour, because a busy bank fills gigabytes in an hour. It must stay well under the 5 seconds after which the father kills, or be done in parts.
- `kv` can refuse all work after a collection that failed, until it is opened again. The bank then has to end and leave the rest to its father.
- Either way it takes a release of strigoi. A long run joins `tools/load.py`, and the README of taram gets the true numbers.
- *Done when* 200,000 commands leave less than 200 MB, the storm of step 2 passes with its limit on, and the audit is right after each death.

**5. Small repairs**, at any time and each on its own. *Done on 31 December.*
- `blood lint` for the root package in `just ci` and in CI, after the 33 warnings are fixed or allowed one by one. All are fixed. One of them hid a fault: a state that the MQTT server never takes, such as one that is too large, held up all others for good.
- vircolac 0.16.5 in both applications. It waits before it asks a server again that refuses, which matters when NATS restarts.

## Next, in taram

fehu, a game economy server in Rust, has solved several of the things that taram's README lists as missing. It is a source of ideas and tests, and not of code: its market makes up prices, and taram's are what players paid.

| | What | From fehu | Done when |
|---|---|---|---|
| **6** | **Accounts for programs.** *Done on 31 December.* Before, whoever reached NATS was master of the realm | Scopes for each service | The merchant cannot fund itself or name a race's winner, and `realm` tries it. Requests to the bank shared one subject, so that was split first. Programs can still read each other's answers |
| **7** | **Keys that can be changed and taken away**, one by one, without making all claims void. *Done on 31 December*, with a number in each key and no digests: see [`DESIGN.md`](taram/DESIGN.md#who-is-who) | fehu cannot rotate a player's key either, so that part is new | A stolen key is dead after one call, and its owner keeps name and coins |
| **8** | **Find where the bank's time goes**, and only then set a goal. *Done on 31 December, see below* | See below | A profile says what a command spends its time on, and this file has a number to aim at, or the reason why there is none |
| **9** | **What came in and went out each day**, by reason. *Done on 31 December*: `taram book`, see its [README](taram/README.md) | Its research puts it next, too | A file or an endpoint with a row for each day and reason, made from the news |

6 and 7 come before anybody opens a gate to strangers.

**About 8.** Measured on a shared machine with 4 cores, 500 players and 32 commands at once, a release build. One thread does all the work, and a command took it some 4.6 ms:

| | A command | |
|---|---|---|
| Looking for the next letter | 1.6 to 1.9 ms | strigoi began at the start of the mailbox each time, and went over every letter that was deleted since `kv` last merged its tables. That was some 2,000 small reads for each command, and three quarters of them were for the mailbox of the news, which all facts go through |
| Flushes | 1.9 ms | Some 12 for each command: each letter is a write of its own, and most writes flush twice, once for the log and once for the note of how long it is |
| Everything else | 1.0 ms | Rules, JSON, NATS and the news |

- **The suspect was innocent.** Writing the whole state of an actor as JSON hardly shows. So receipts and offers under keys of their own would bring little.
- **The first repair is made**, with strigoi 0.7.4: the search goes on where the last one ended. In three runs of `load.py` in turns, with 32 at once, the bank did some 280 commands a second in place of 190.
- **The second repair is made, too**, with strigoi 0.8.0: all letters of a command reach the disk together, and no answer goes out before. A command makes 2.8 flushes in place of 9.4. In three runs in turns, with 32 at once, the bank did 479 to 567 commands a second in place of 228 to 323. That is some 1.7 times as many, and the goal was twice. Without any flush at all it was 2.8 times, on another day, so flushes are no longer most of what is left.
- **fehu's way, one flush for many commands**, was tried in a copy on 1 January, and reaches the goal. The bank takes what waits, up to a number, puts all of it on disk together, and only then answers. Three runs in turns, 500 players and 32 commands at once, on a faster machine than above, so only the columns compare:

| | Commands a second | Half within | 99% within |
|---|---|---|---|
| Before the second repair (0.16.0) | 519 to 587 | 53 to 60 ms | 80 to 108 ms |
| 0.19.0 | 883 to 928 | 33 to 34 ms | 70 to 85 ms |
| Up to 8 share a flush | 1,448 to 1,508 | 20 to 21 ms | 64 to 65 ms |
| Up to 32 share a flush | 1,560 to 1,733 | 16 to 17 ms | 59 to 68 ms |

- **Nobody waits longer for it**, because nobody waits for company: a command that comes alone is done alone, and as fast as before (1.2 to 1.3 ms, in one run).
- **Where the time goes now**, in one run with 32 at once: 0.65 ms of work, 0.29 ms for the flush, 0.27 ms for the news, for each command. With 32 to a flush it is 0.48, 0.03 and 0.12 ms. The news gain because their letters share a flush, too. Each of them still waits for the answer of JetStream by itself.
- **It is built**, for up to 32: three runs in turns gave 1,572 to 1,694 commands a second with 32 at once, where 0.19.0 gave 827 to 953. A backup waits for the end of the round, and `realm answered` kills a bank that has said yes to many at once. Answers that went out a moment before the flush passed that check, because no kill is quick enough. So a test cuts the power at each write, and that one fails then.
- **The news, several letters at a time, was tried and is not built.** In a copy, the bank gave JetStream the facts of all letters that waited at once, and not one letter after the other. Five runs on 1 January in turns, 500 players, nothing else running:

| Commands at once | One letter at a time (0.20.0) | Several | More, on average |
|---|---|---|---|
| 1 | 639 to 815 a second | 692 to 797 | 0.5% |
| 8 | 1,122 to 1,263 | 1,252 to 1,340 | 11% |
| 32 | 1,225 to 1,350 | 1,372 to 1,536 | 13% |

  - It helps only a busy bank, and nobody waits for the news: with 32 at once they were at most 22 facts behind at the end, and caught up within 5 ms.
  - It costs more than it brings. The bank would keep what waits in memory a second time, and the order would hang on a condition between the messages of a batch.
  - If the bank is ever too slow again, this is how the copy did it: each fact but the first of a batch names the one before it in `Nats-Expected-Last-Msg-Id`. So the stream takes none after one that was lost, and only letters whose facts all arrived are over. No run had a gap, a repeat or a wrong order, but nobody has killed a bank in the middle of a batch.

## Later

- **Work that takes time**: a recipe that is ready in an hour. *Done on 31 December.* Recipes could take a week before, and what they made came once, also after a crash. But nobody could see what was in the making, or take it back. Now `/me` shows it and `stop` takes it back, see [`DESIGN.md`](taram/DESIGN.md#work-that-takes-time).
- **Contests**: a wager whose result a program counts from the news, such as who sells the most by six o'clock, with a table of who leads. *Done on 31 December.* `taram contests` does it out of a budget of its own, and two friends who sell to each other get nowhere, see [`DESIGN.md`](taram/DESIGN.md#contests).
- **Holds**, coins set aside until somebody else answers. Only with the first feature that needs them, such as an auction. *Done on 1 January*, with auctions: `auction` and `bid`. They needed no new way to hold anything, see [`DESIGN.md`](taram/DESIGN.md#auctions).
- **The plant's model on real data.** A public set of load data would say whether the forecast is worth anything. *Measured on 1 January:* it is not. It loses to "the next hour will be as this one" in 81% of 360 buildings, see [ADR 0014](docs/adr/0014-the-forecast-on-real-buildings.md).
- **A model for the change** to the next hour in place of one for the load. *Done on 1 January.* Trained on the building itself it is better than no model in 98% of them. Ours is not, because it knows only made-up data.
- **A model for each site**, and a way to train it from the readings of the site. *Done on 1 January.* `sfandrei record` keeps the readings and `model/learn.py` makes the models. On real buildings that beats no model in 91% of them after three months, see [ADR 0015](docs/adr/0015-a-model-for-each-site.md).
- **Limits for each site**: one grid connection is not like the other. *Done on 1 January.* `LIMIT_KW=400,north=650`.
- **The plant's streams**: a stream of kvisl that hangs was noticed by nobody. *Done on 1 January.* It has a pulse now ([ADR 0003](docs/adr/0003-who-may-beat.md)).
- **Measure or drop** pricolici's moving limit at the desk. *Measured on 1 January:* it stays. No fixed limit is good both for a crowd of questions and for answers over a slow server, see [ADR 0008](docs/adr/0008-the-waiting-room.md). It starts at the top now.
- **Other weather for a site with a model of its own.** *Measured on 1 January, and not built:* such a model says more about the weather than is true, and is better than one without the weather in only 32 to 42% of the tries, see [ADR 0011](docs/adr/0011-what-if.md).
- **More applications.** Until 2 January this file ruled out a fourth one. It no longer does. The first step is a starter, `just new` in [dreyri](https://github.com/aoprisan/dreyri): a web app with accounts, a database and an API that stands on its own.

## Not now

- **Real money in taram.** Coins stay play money. Wagers with coins that can be bought are a question for a lawyer before they are one for us, and fehu's research says to decide on separate wallets for bought and earned coins before the first payment.
- **Paid random rewards.** fehu's [research](https://github.com/aoprisan/fehu/blob/main/docs/feature-research.md) has the studies: spending on them goes with problem gambling, r = 0.26 over 15 studies in one meta-analysis.
- **fehu's economy API as another server in Blood.** Three servers speak it already (fehu, bifrost and galdr), and taram has a design of its own.
- **Several banks.** First see what one can do after step 8.
- **Real equipment for the plant.** Blood is pre-alpha, and nobody has audited its TLS.

## How it was measured

- The suites: `blood pkg fetch`, `check --all-errors`, `test` and `lint` in each package; `tools/night.sh`; `tools/storm.py 45`; `tools/realm.py`; `tools/load.py 4`; `tools/orders.py`; `tools/trials.py`.
- The disk: the crowd of `tools/load.py` in batches of 20 seconds, the bank's son killed after each size, and the time until it says `open`. One run. An fsync takes 0.11 ms there.
- A second reviewer read the code and this file. The order of the steps, the doubts about step 8 and the cheap way in step 4 come from there.
- CI: the steps of the run on `main` for 0.15.0, and all 161 runs of the workflow so far.
