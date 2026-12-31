# Roadmap

Written on 31 December 2026, at 0.15.0. It says where the three applications stand, what comes next and in which order, and what we leave alone. Nothing here is promised, and each step says when it is done.

## In short

1. **Fix the bank's disk in taram first.** Its folder grew to 5.4 GB in 200,000 commands, and nearly all of that is garbage.
2. **Retire usturoi.** It has answered its questions, and it costs 30% of each CI run.
3. **Then put the work into taram**: keys, backup, throughput, and only after those new features.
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
- **The hourly storm has run on its schedule once**, and passed. There is nothing like it for taram.
- **Versions**: Blood 0.0.28 and seven libraries are the newest. vircolac is at 0.16.1, and 0.16.5 is out.
- **The plant's root package is not lint-clean**: `blood lint` gives 33 warnings there and fails. The other packages run it in CI, the root does not.

### The fault: the bank never gives disk back

The README of taram says 3 to 7 KB for each command, measured over a few seconds. Over a longer time it is far more. 500 players, 32 commands at once, a release build:

| Commands | Folder | A new life opens after |
|---:|---:|---:|
| 6,700 | 31 MB | 0.15 s |
| 26,900 | 433 MB | 0.50 s |
| 103,400 | 2,584 MB | 0.25 s |
| 202,900 | 5,433 MB | 0.30 s |

That is about 27 KB for each command, and it grows in a straight line. At 20 commands a second it would be some 45 GB a day.

- **Why**: `kv` puts values of 1 KB and more into blob files. A wallet with its receipts or an order book is that big, and is written anew with each command. The old copies are only given back by `KvDb.blob_gc`, and strigoi never calls it.
- **The remedy works.** On a copy of a folder with 8.2 GB of blobs, 20 MB were alive. `blob_gc(50)` and a compaction took 2.4 seconds together and left 16 MB. The bank opened that folder, and the audit was right to the coin.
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

- 158 of 523 seconds of a CI run, and 3 of the 5 runs that failed. At least two of those three were faults of the trial scripts and not of the kitchen.
- 18 commits have touched it since its last feature. In its Blood code they changed the versions and two lines.
- Every new Blood and every library release has to be tried in three applications instead of two.
- What it still lacks, such as keys for the apps at the door, is work that taram needs more.

**So: retire it.** The one real loss is an example of Sparkplug in an application. If somebody misses that, the plant's batteries are a better home for it than a kitchen.

## Now

**1. The bank's disk** (strigoi, then taram)
- strigoi gets a way to collect garbage in an open `Crypt`, and a release.
- The bank and the quests call it when they tidy. A collection must stay well under the 5 seconds after which the father kills, so it has to be measured, and be done in parts if it is too long. Do it by size as well as by the hour: a busy bank fills gigabytes in an hour.
- A long run joins `tools/load.py`, and the README gets the true numbers.
- *Done when* 200,000 commands leave less than 200 MB, `just realm` passes with collections while programs are killed, and the audit is right after each.

**2. Retire usturoi**
- Keep what it found: move "What they changed in the plan" and the table about full stations into `docs/adr/0013-what-the-kitchen-taught.md`, with a link to the tag `v0.15.0`.
- Remove `usturoi/`, its step in `ci.yml`, and the kitchen in `operator/`: `kitchen.blood`, the `Mode` and `Kitchen` messages, `kitchen_ways`, `SERVICE=usturoi`, and their tests.
- Correct the texts that name it: README, `CLAUDE.md`, `AGENTS.md`, the comment on `just admin`, and taram's README and `DESIGN.md`.
- *Done when* `git grep -i usturoi` finds only the changelog, the ADR and this file, CI is green and more than two minutes shorter, and `just show` still opens the plant's admin pages.

**3. Two gaps in the checks**
- `blood lint` for the root package in `just ci` and in CI, after the 33 warnings are fixed or allowed one by one.
- An hour of random deaths for taram every night, like the storm, with the audit after each and a limit on the size of the folder. `just realm` kills only by its script, and is too short to see a disk fill up.

**4. vircolac 0.16.5** in both applications. It waits before it asks a server again that refuses, which matters when NATS restarts. A step of its own.

## Next, in taram

[fehu](https://github.com/aoprisan/fehu), a game economy server in Rust, has solved several of the things that taram's README lists as missing. It is a source of ideas and tests, and not of code: its market makes up prices, and taram's are what players paid.

| | What | From fehu | Done when |
|---|---|---|---|
| **5** | **Keys that can be changed and taken away**, one by one, without making all claims void | Digests of keys, not keys. fehu cannot rotate a player's key either, so that part is new | A stolen key is dead after one call, and its owner keeps name and coins |
| **6** | **Accounts for programs.** Today whoever reaches NATS is master of the realm | Scopes for each service | The merchant cannot fund itself or name a race's winner, and `realm` tries it. The plant's `tools/nats.conf` shows how |
| **7** | **Backup and restore** of the bank while it runs | A snapshot from one consistent moment | A copy from under load opens elsewhere with the right audit |
| **8** | **Throughput.** Some 240 to 270 commands a second here. Each letter is a write of its own | One flush for all that arrived meanwhile. fehu reports 5,900 transfers a second instead of 1,900 with 32 clients, on another machine | At least 1,000 a second with 32 at once, and no answer before its flush. If strigoi cannot do that, write down why |
| **9** | **What came in and went out each day**, by reason | Its research puts it next, too | A file or an endpoint with a row for each day and reason, made from the news |

5 and 6 come before anybody opens a gate to strangers. 8 comes after 1, because more commands fill the disk faster.

## Later

- **Work that takes time**: a recipe that is ready in an hour. fehu's jobs show the rules: inputs go at the start, outputs come once, also after a crash.
- **Contests**: a wager whose result a program counts from the news, such as who sells the most by six o'clock, with a table of who leads. Quests count already and races settle already, so this is a program next to the platform.
- **Holds**, coins set aside until somebody else answers. Only with the first feature that needs them, such as an auction.
- **The plant's model on real data.** A public set of load data would say whether the forecast is worth anything. So far nobody knows.
- **The plant's streams**: a stream of kvisl that hangs is noticed by nobody (ADR 0003).
- **Measure or drop** pricolici's moving limit at the desk. The kitchen found no gain in one, and a fixed limit is simpler.

## Not now

- **No fourth application.** Two are enough to show what the libraries do.
- **Real money in taram.** Coins stay play money. Wagers with coins that can be bought are a question for a lawyer before they are one for us, and fehu's research says to decide on separate wallets for bought and earned coins before the first payment.
- **Paid random rewards.** fehu's [research](https://github.com/aoprisan/fehu/blob/main/docs/feature-research.md) has the studies: spending on them goes with problem gambling, r = 0.26 over 15 studies in one meta-analysis.
- **Fehu's economy API as another server in Blood.** Three servers speak it already, and taram has a design of its own.
- **Several banks.** First see what one can do after step 8.
- **Real equipment for the plant.** Blood is pre-alpha, and nobody has audited its TLS.

## How it was measured

- The suites: `blood pkg fetch`, `check --all-errors`, `test` and `lint` in each package; `tools/night.sh`; `tools/storm.py 45`; `tools/realm.py`; `tools/load.py 4`; `tools/orders.py`; `tools/trials.py`.
- The disk: the crowd of `tools/load.py` in batches of 20 seconds, the bank's son killed after each size, and the time until it says `open`. One run. An fsync takes 0.11 ms there.
- CI: the steps of the run on `main` for 0.15.0, and all 161 runs of the workflow so far.
