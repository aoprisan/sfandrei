# Handover, 1 January 2027

For whoever goes on from here in a new session. Delete this file when its list is done. What is always true is in `CLAUDE.md`, what is planned and why in `ROADMAP.md`, and what changed in `CHANGELOG.md`.

## Where things stand

- **0.19.0 is out.** `main` has Blood 0.0.30 on top, in `CHANGELOG.md` under "Not released yet".
- **Everything in `ROADMAP.md` is done or decided**, apart from the flush below. usturoi is gone.
- **The nine libraries are merged for Blood 0.0.30**, each in `main` of its own repository. Their tags are not out.

## First: the tags

Only the owner publishes tags. Until then the READMEs of the libraries name versions that do not exist yet.

| Library | Tag wanted on `main` | Library code |
|---|---|---|
| skeyti | v0.3.4 | two comparisons in the Sparkplug host, or 0.0.30 refuses it |
| vircolac | v0.16.6 | one call in the SignalR client, which we do not use |
| kvisl, leikari | v0.2.3 | the same |
| draculea, transilvania | v0.3.4 | the same |
| pricolici | v0.2.4 | the same |
| strigoi | v0.8.1 | the same |
| dreyri | none needed | the same. Its changelog has an "Unreleased" part |

`package.blood` and `taram/package.blood` take **skeyti by `rev`**, the merge commit for 0.0.30. The others are still on their tags from before, which work with 0.0.30.

When the tags are out:

1. Put all of them into `package.blood` and `taram/package.blood`, skeyti back from `rev` to `tag`. Run `blood pkg update` and `blood pkg fetch` in both.
2. Change the versions at the end of `docs/index.html`, and the skeyti sentence in `CHANGELOG.md`.
3. Run the checks below, then prepare a release if the owner wants one.

## Next: one flush for many commands, in taram's bank

Tried in a copy, not built. It does 1,450 to 1,730 commands a second where 0.19.0 does 880 to 930, and a command that comes alone is as fast as before. The numbers are in `ROADMAP.md`, step 8.

How the copy did it: the bank takes what waits, up to 8 or 32 commands, puts all of it into one of strigoi's sheaves (`Crypt.gather` and `bind`; they nest, and only the outer `bind` flushes), and answers after the flush.

Before it may be merged:

- **No answer before the flush.** Anything else breaks the promise of the bank.
- **A backup must not copy the folder in the middle of a batch.** Today it runs between two pieces of work.
- **`realm answered` has to kill a bank that has said yes to many at once**, and `tools/storm.py` has to fail when the answer goes out first. Take the guarantee out in a copy and see.
- The news still waits for JetStream letter by letter. That is the next limit, and a piece of work of its own.

After that: auctions for more than wood in the browser game. The backend has them for every good.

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

## What was learned about Blood 0.0.30

- `field == .Some(x)` through a borrowed view is refused. Write `field is .Some(y) && y == x`.
- `std.os.from_raw` needs `.Ffi`. Tests on the simulated network take `std.os.Fd.virtual(id)`.
- `msgpack.Reader.with_options` is gone, and `Reader.new` takes the options.
- **Journals go both ways between 0.0.28 and 0.0.30**, with table files too: 300 wallets, four changes, nothing lost. An activation that waited for a person under 0.0.28 went on under 0.0.30, and the battery of the other one was not called again. 0.0.29 was not tried.
- `kvisl/CLAUDE.md` has a list of compiler faults to retry with every Blood. Nobody has done that on 0.0.30.
- The checksum of the Blood archive in pricolici's CI was calculated from the download, not compared with a published one.

## Agreements

- No pull request, no merge and no tag without the owner's word. Tags are the owner's in any case.
- All of these repositories are public. Nothing about the owner, other projects or private data goes into them.
- Rules for the code, above all "value moves only inside letters" and "never settle a doubt from silence", are in `CLAUDE.md`.
