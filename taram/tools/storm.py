#!/usr/bin/env python3
"""A storm over the realm: for as many seconds as you say (default 45), things die at random while a crowd plays.

    tools/storm.py [SECONDS] [SEED]

Two realms at once, each with servers of its own, 24 players and all seven programs. Sons are killed and frozen, fathers are killed or asked
to stop, and NATS and Mosquitto die and come back. Before most deaths of the bank it gets a pile of work, so that it dies in the middle. After each strike the bank has to add up. Every ten minutes at most it gets calm, everything
is counted as in `tools/realm.py`, and a new realm begins. It fails if

- a coin or a good is missing or too many, or a command that is sent again does something again
- the last backup from the middle of the storm is no bank that adds up
- a gift or a find does not arrive exactly once, or a player was told of a find that never came
- wallets, quests, prices and the news tell different stories
- a son outlives its father, a program says that a person has to look, or something traps
- somebody gets no answer for a minute

It only warns if the bank's folder is larger than FOLDER_MB (default 100), as long as nothing gives disk back: see ROADMAP.md.

The seed fixes what the storm decides to do, but not how fast the programs are: the same seed gives a similar storm, not the same one. AT_ONCE
says how many realms there are at a time, and KEEP is a folder for the logs of a realm that failed.
"""
import base64, collections, concurrent.futures, json, os, pathlib, random, shutil, signal, subprocess, sys, threading, time, traceback
import realm

SECONDS = int(sys.argv[1]) if len(sys.argv) > 1 else 45
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else int(time.time())
AT_ONCE = int(os.environ.get("AT_ONCE", "2"))
FOLDER_MB = int(os.environ.get("FOLDER_MB", "100"))
ROUND = 600
# They do nothing but take gifts. Whoever plays wakes their own wallet all the time, and hides that the bank has forgotten a letter to it.
QUIET = [f"quiet-{n}" for n in range(24)]
ROLES = ("bank", "world", "gate", "derby", "merchant", "quests", "prices")
# A father gives up at the sixth death within a minute, which is what he is for. Before that he is struck himself, and the next one counts anew.
DEATHS, WINDOW = 3, 65
started = time.time()


def tell(text): print(f"{time.time() - started:6.1f} s  {text}", flush=True)


class Told:
    """The news as the stream has it. Whoever listens live misses what is said while NATS is dead."""
    over = False

    def __init__(self, r): self.realm, self.read, self.seen = r, 0, {}

    def news(self):
        line = realm.Line(self.realm.nats, "in.*")
        def answer(subject, what):
            line.ask(subject, what)
            got = line.heard(10)
            assert got, f"no answer from {subject}"
            return got[0][1]
        last = answer("$JS.API.STREAM.INFO.TARAM_NEWS", {})["state"]["last_seq"]
        while self.read < last:
            some = range(self.read + 1, min(last, self.read + 200) + 1)
            for n in some: line.ask("$JS.API.STREAM.MSG.GET.TARAM_NEWS", {"seq": n})
            left = len(some)
            while left:
                got = line.heard(10)
                assert got, "the stream does not say what is in it"
                left -= len(got)
                for _, x in got:
                    x = json.loads(base64.b64decode(x["message"]["data"]))
                    assert self.seen.setdefault(x["n"], x) == x, (self.seen[x["n"]], x)
            self.read = some[-1]
        line.s.close()
        assert sorted(self.seen) == list(range(1, len(self.seen) + 1)), f"{len(self.seen)} facts, and the last is {max(self.seen)}"
        return [self.seen[n] for n in sorted(self.seen)]

    def facts(self): return [next(iter(x["fact"].items())) for x in self.news()]


class Storm:
    def __init__(self, r, seed):
        self.r, self.dice, self.counts, self.deaths = r, random.Random(seed), collections.Counter(), collections.defaultdict(list)
        # What the storm hands to the bank itself: all of it, and what nobody has confirmed yet.
        self.gifts, self.open, self.asked = [], {}, {}
        self.backups = 0

    def pile(self):
        """Work for the bank, as much as keeps it busy for a moment."""
        line, self.asked = realm.Line(self.r.nats, "in.*"), {}
        for n in range(20):
            for subject in ("taram.bank", "taram.found"):
                g = {"who": self.dice.choice(QUIET), "id": f"storm-{len(self.gifts)}", "coins": 0, "goods": [{"good": "stone", "n": 1}]}
                # Coins go from the treasury to the wallet, so for a moment they are nowhere but in a letter.
                if subject == "taram.bank" and n % 2: g["coins"], g["goods"] = 1, []
                self.gifts.append(("coins" if g["coins"] else subject, g["who"], g["id"]))
                self.open[g["id"]] = subject, {"Give": {"gift": g}} if subject == "taram.bank" else g
                self.asked[f"in.{line.ask(*self.open[g['id']])}"] = g["id"]
        return line

    def feed(self):
        """Without this the crowd is broke after a minute, and all that a long storm sees is a no."""
        for n in range(24):
            g = {"who": f"p{n}", "id": f"storm-{len(self.gifts)}", "coins": 100, "goods": [{"good": "wood", "n": 10}, {"good": "plank", "n": 5}]}
            self.gifts.append(("coins", g["who"], g["id"]))
            self.open[g["id"]] = "taram.bank", {"Give": {"gift": g}}
        self.deliver()

    def confirmed(self, line, wait):
        """What was confirmed is never sent again, so nobody but the bank can make good for what it forgets."""
        got = line.heard(wait)
        for to, x in got:
            k = self.asked.pop(to, None)
            if x.get("status") == 200 or "stream" in x and "error" not in x: self.open.pop(k, None)
        return got

    def deliver(self, patience=60):
        """The same gifts with the same ids until each is confirmed, as every program has to."""
        end = time.time() + patience
        while self.open and time.time() < end:
            self.look()
            try:
                line, self.asked = realm.Line(self.r.nats, "in.*"), {}
                for k, (subject, what) in list(self.open.items())[:100]: self.asked[f"in.{line.ask(subject, what)}"] = k
                until = time.time() + 5
                while self.asked and time.time() < until: self.confirmed(line, 1)
                line.s.close()
            except OSError: time.sleep(0.2)
        assert not self.open, f"nobody confirmed {self.open}"

    def once(self, facts):
        """Each gift and each find has arrived, and once."""
        coins = sorted(f["id"] for k, f in facts if k == "Rewarded" and f["id"].startswith("storm-"))
        want = sorted(id for kind, _, id in self.gifts if kind == "coins")
        assert coins == want, f"coins that came once too often or never: {collections.Counter(coins) - collections.Counter(want)}, {collections.Counter(want) - collections.Counter(coins)}"
        for who in QUIET:
            for kind, subject in (("Given", "taram.bank"), ("Found", "taram.found")):
                want = sum((k, w) == (subject, who) for k, w, _ in self.gifts)
                have = sum(f["n"] for k, f in facts if k == kind and f["who"] == who and f["good"] == "stone")
                assert have == want, f"{who} should have been {kind.lower()} {want} stones, and it was {have}"

    def alive(self, pid):
        """Whether this is still a program of ours. A number may be given out again."""
        try: return str(realm.PROGRAM) in pathlib.Path(f"/proc/{pid}/cmdline").read_text() and pathlib.Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
        except OSError: return False

    def whole(self): return sorted((p for p in self.r.dir.glob("vault.backups/b-*") if p.suffix != ".part"), key=lambda p: int(p.name[2:]))

    def back_up(self):
        """While everybody plays, and now and then while the bank is about to die. Whatever has its name afterwards has to be whole."""
        self.backups += 1
        p = subprocess.Popen([str(realm.PROGRAM), "backup", f"nats://127.0.0.1:{self.r.nats}", f"b-{self.backups}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if self.whole() and self.dice.random() < 0.5:
            time.sleep(self.dice.uniform(0, 0.03))
            self.fell("bank", "orphan", self.r.son("bank"))
            self.deaths["bank"] = []
        try: p.wait(100)
        finally: p.kill()

    def last_backup(self):
        """Another bank on a copy of the last one. It may be from any moment, but nothing may be missing."""
        # In a short storm the bank may have been away each time.
        if not self.whole(): self.back_up()
        there = self.whole()
        assert there, "no backup came about, not even in the calm"
        other = realm.Realm(f"{self.r.dir.name}-back", "bank")
        shutil.copytree(there[-1], other.dir / "vault")
        with other: other.audit()
        return f"{len(there)} backups, and a bank adds up on the last one with {len(list(there[-1].iterdir()))} files"

    def tired(self, who):
        self.deaths[who] = [t for t in self.deaths[who] if time.time() - t < WINDOW]
        return len(self.deaths[who]) >= DEATHS

    def strike(self):
        what = self.dice.choices(["kill", "freeze", "orphan", "stop", "nats", "mosquitto"], [10, 2, 2, 1, 2, 1])[0]
        if what in ("nats", "mosquitto"):
            self.r.kill(what)
            time.sleep(self.dice.uniform(0, 3))
            self.r.start(what)
            self.r.until(lambda: self.r.open(getattr(self.r, "mqtt" if what == "mosquitto" else what)), what)
            self.counts[f"{what} dead"] += 1
            return
        # The bank has everything of value, so half of it all is for the bank.
        who = self.dice.choice(ROLES[1:] + ("bank",) * (len(ROLES) - 1))
        if self.tired(who) and what in ("kill", "freeze"): what = "orphan"
        son = self.r.son(who)
        self.deaths[who] = self.deaths[who] + [time.time()] if what in ("kill", "freeze") else []
        self.counts[f"{who} {what}"] += 1
        line = None
        if who == "bank" and what != "stop" and self.dice.random() < 0.8:
            line = self.pile()
            time.sleep(self.dice.uniform(0.005, 0.15))
        try: self.fell(who, what, son)
        finally:
            if line:
                while self.confirmed(line, 0.05): pass
                line.s.close()

    def fell(self, who, what, son):
        if what in ("kill", "freeze"):
            if self.alive(son): os.kill(son, signal.SIGKILL if what == "kill" else signal.SIGSTOP)
            return
        father = self.r.alive[who]
        father.kill() if what == "orphan" else father.terminate()
        code = father.wait(10)
        assert what == "orphan" or code == 0, f"the father of {who} was asked to stop and left with {code}"
        self.r.until(lambda: not self.alive(son), f"the end of the son of {who}", 8)
        self.r.start(who)

    def look(self, roles=ROLES):
        """Fathers that gave up are started again, as systemd would. One that wants a person is a fault here."""
        for who in roles:
            code = self.r.alive[who].poll()
            if code is None: continue
            assert code == 1, f"{who} left with {code}: {self.r.log(who)[-600:]}"
            self.counts[f"{who} gave up"] += 1
            self.r.start(who)

    def audit(self, patience=60):
        """The bank may be away, but what it says has to be right."""
        end = time.time() + patience
        while time.time() < end:
            self.look()
            try: p = subprocess.run([str(realm.PROGRAM), "ask", f"nats://127.0.0.1:{self.r.nats}", "bank", '"Audit"'], capture_output=True, text=True, timeout=20)
            except subprocess.TimeoutExpired: continue
            a = json.loads(p.stdout) if p.stdout else None
            # It says 500 when it does not add up, and then it must not get a second try.
            if a and "supply" in a:
                assert a["ok"] and a["coins"] == a["supply"], f"the bank does not add up: {a}"
                return
            time.sleep(0.1)
        raise AssertionError(f"no audit for {patience} s: {self.r.log('bank')[-800:]}")


def folder(r): return sum(p.stat().st_size for p in (r.dir / "vault").rglob("*") if p.is_file()) / 1e6


def patient(check, seconds=60):
    """The programs next to the bank may still be catching up."""
    end = time.time() + seconds
    while True:
        try: return check()
        except (AssertionError, KeyError):
            if time.time() > end: raise
            time.sleep(1)


def one(name, seed, seconds):
    with realm.Realm(name, *ROLES) as r:
        r.ears = Told(r)
        s = Storm(r, seed)
        crowd = [realm.Player(r, f"p{n}") for n in range(24)]
        for p in crowd: r.rich(p.name, 1000, wood=100, plank=50, stone=50)
        for quiet in QUIET: r.ask("bank", {"Join": {"who": quiet, "claim": "nobody plays them"}})
        stop, end, fed, saved = threading.Event(), time.time() + seconds, time.time(), time.time()
        with concurrent.futures.ThreadPoolExecutor(len(crowd)) as pool:
            jobs = [pool.submit(realm.idle, r, p, random.Random(f"{seed} {p.name}"), stop) for p in crowd]
            try:
                while time.time() < end:
                    time.sleep(min(s.dice.expovariate(1 / 0.8), 4))
                    s.strike()
                    if time.time() - fed > 15:
                        s.feed()
                        fed = time.time()
                    if time.time() - saved > seconds / 8:
                        s.back_up()
                        saved = time.time()
                    # Now and then the next one comes before anybody is back.
                    if s.dice.random() < 0.75: s.audit(), s.deliver()
                    for j in jobs:
                        if j.done(): j.result()
                s.audit()
            finally: stop.set()
            for j in jobs: j.result()
        # The calm after it.
        s.look()
        for w in ROLES: r.until(lambda: s.alive(r.son(w)), f"a living {w}")
        s.audit()
        s.deliver()
        saved = s.last_backup()
        size, n = folder(r), sum(len(p.done) for p in crowd)
        kinds = {a for p in crowd for a, _, c, _ in p.done if c < 300}
        story = realm.ledger(r, crowd)
        again = realm.once_more(r, crowd)
        story += patient(lambda: realm.quest_book(r, crowd)) + realm.price_book(r)
        s.once(r.ears.facts())
        # Counting stops the derby and the merchant.
        s.look([w for w in ROLES if w not in ("derby", "merchant")])
        for w in ROLES: assert "blood trap" not in r.log(w), f"{w} trapped: {r.log(w)[-800:]}"
        assert seconds < 30 or kinds >= {"walk", "gather", "buy", "sell", "make", "bet", "pay"} and sum(s.counts.values()) >= seconds / 15, f"the storm was too weak to prove anything: {kinds}, {s.counts}"
        tell(f"{name}: {sum(s.counts.values())} strikes: " + "; ".join(f"{k}: {v}" for k, v in sorted(s.counts.items())))
        tell(f"{name}: {n} commands, {again} of them sent again, and {len(s.gifts)} gifts and finds; {saved}. {story}")
        if size > FOLDER_MB:
            text = f"{name}: the bank's folder has {size:.0f} MB after {n} commands, and should stay under {FOLDER_MB}"
            print(f"::warning title=The bank's folder::{text}" if "GITHUB_ACTIONS" in os.environ else f"warning: {text}", flush=True)
        else: tell(f"{name}: the bank's folder has {size:.0f} MB")


def lane(i):
    """One realm after the other."""
    rounds = max(1, round(SECONDS / ROUND))
    for n in range(rounds):
        name, seed = f"storm-{i + 1}-{n + 1}", SEED + 1000 * i + n
        try: one(name, seed, SECONDS / rounds)
        except Exception as e:
            print(f"storm: FAILED with seed {SEED}: {name}: {type(e).__name__}: {e}\n{''.join(traceback.format_tb(e.__traceback__)[-3:])}", file=sys.stderr, flush=True)
            if "KEEP" in os.environ:
                keep = pathlib.Path(os.environ["KEEP"], name)
                keep.mkdir(parents=True, exist_ok=True)
                for x in (realm.WORK / name).glob("*.log"): shutil.copy(x, keep)
            return False
        # A folder can have a gigabyte.
        shutil.rmtree(realm.WORK / name, ignore_errors=True)
    return True


if __name__ == "__main__":
    tell(f"seed {SEED}, {SECONDS} s, {AT_ONCE} realms at once")
    try:
        subprocess.run(["blood", "build", "taram.main", "-o", realm.PROGRAM], cwd=realm.HERE, check=True, stdout=subprocess.DEVNULL)
        with concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool: good = list(pool.map(lane, range(AT_ONCE)))
    finally: shutil.rmtree(realm.WORK, ignore_errors=True)
    if all(good): tell("ok: not a coin and not a plank too many or too few")
    raise SystemExit(not all(good))
