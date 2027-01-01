# Handover, 1 January 2027

For whoever goes on from here in a new session. Delete this file when its list is done. What is always true is in `CLAUDE.md`, what is planned and why in `ROADMAP.md`, and what changed in `CHANGELOG.md`.

## Where things stand

- **0.20.0 is out**, with the shared flush of taram's bank and Blood 0.0.30. On top of it is the browser game with auctions for every good, see `CHANGELOG.md`.
- **Everything in `ROADMAP.md` is done or decided**. usturoi is gone.
- **The nine libraries are merged for Blood 0.0.30**, and both apps use the tags for it. dreyri needs none, as its library is the same as in v0.10.0.

## Next

One thing is open, and the owner decides:

- **The news, several letters at a time.** Each letter still waits for JetStream by itself (`Vault.tell_news` and `tell_all`).
  - Do not expect much: with 32 commands to a flush, the news took some 0.12 ms of 0.63 ms for each command. So at most a fifth more commands a second. Try it in a copy first, and build it only if it shows.
  - The facts have to keep their numbers and their order, without a gap, also if the bank dies in the middle of a batch or the stream takes only a part of it. A letter is over only when all its facts are in the stream.

## What was learned about the gate

- **A program that is away makes the gate refuse others.** pricolici counts each 503 of a handler as `Overload`, and the gate answers 503 when nobody listens, such as quests in a game without them. A page that asked for quests and contests every second got 503 for `/me` and `/region`, too. The page now asks once a minute. The gate is as it was: another client can still run into it.
- Somebody who has never walked is at home, but `/region/X/Y` does not list them.

## How to check

`just` may be missing in a cloud container. These are the same:

```bash
export PATH=$HOME/.blood/bin:$PATH
```

```bash
for d in . operator taram taram/web; do (cd $d && blood pkg fetch && blood check --all-errors && blood test && blood lint); done
```

- All four are clean, lint included.
- Plant: `tools/night.sh`, `tools/storm.py 45`. taram, in its folder: `tools/realm.py` (all scenarios take some minutes, names as arguments pick some) and `tools/storm.py 45`.
- They need Mosquitto and nats-server. Two at once can disturb each other's ports and timing, so run the slow ones one after the other.
- For a Blood beside the pinned one, install it and change `toolchain:` in a copy. The manifest picks the version.

## What was learned about testing the bank

- **A kill does not find everything.** strigoi keeps letters without a flush in the memory of the process, so a kill loses them. But an answer that goes out a fraction of a millisecond before the flush is never caught that way. The test in `taram/bank_tests.blood` that cuts the power at each write finds it.
- **Whoever beats more often has to ask whether all is well.** The bank stops beating on purpose when one of its threads hangs. More beats, without that question, would have kept it alive for good.
- **Compare builds in turns**, old and new, on the same machine and the same day. The same code differs by a third from one day to another.
- **Before a release**, kill a realm of the last version with work on its way, go on with the new one, back, and forward again. Then look for what it had said yes to, and at the audit, the news and the book.

## What was learned about Blood 0.0.30

- `field == .Some(x)` through a borrowed view is refused. Write `field is .Some(y) && y == x`.
- `std.os.from_raw` needs `.Ffi`. Tests on the simulated network take `std.os.Fd.virtual(id)`.
- `msgpack.Reader.with_options` is gone, and `Reader.new` takes the options.
- **Journals go both ways between 0.0.28 and 0.0.30**, with table files too: 300 wallets, three changes, nothing lost. An activation that waited for a person under 0.0.28 went on under 0.0.30, and the battery of the other one was not called again. 0.0.29 was not tried.
- `kvisl/CLAUDE.md` has a list of compiler faults to retry with every Blood. Nobody has done that on 0.0.30.
- The checksum of the Blood archive in pricolici's CI was calculated from the download, not compared with a published one.

## Agreements

- No pull request, no merge and no tag without the owner's word. Tags are the owner's in any case.
- All of these repositories are public. Nothing about the owner, other projects or private data goes into them.
- Rules for the code, above all "value moves only inside letters" and "never settle a doubt from silence", are in `CLAUDE.md`.
