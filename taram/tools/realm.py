#!/usr/bin/env python3
"""Runs the whole realm for real, with a crowd of players, kills parts of it, and counts the money.

    tools/realm.py [NAME...]

NATS_SERVER names the program if it is not on the PATH. Every check has servers of its own, and they run side by side.
"""
import concurrent.futures, getpass, json, os, pathlib, random, re, shutil, socket, subprocess, sys, tempfile, threading, time, traceback, urllib.error, urllib.request

HERE = pathlib.Path(__file__).resolve().parent.parent
WORK = pathlib.Path(tempfile.mkdtemp(prefix="taram-"))
NATS = os.environ.get("NATS_SERVER", "nats-server")
MOSQUITTO = shutil.which("mosquitto") or "/usr/sbin/mosquitto"
PASSWORD = "only for this test"
# For NATS, where it cannot have a space.
PASSWORDS = "OnlyForThisTest"
ACCOUNTS = ("bank", "world", "gate", "derby", "merchant", "quests", "contests", "prices", "owner")
PROGRAM = WORK / "taram"
GAME = HERE / "games" / "meadow.json"
STALL = HERE / "games" / "stall.json"
QUESTS = HERE / "games" / "quests.json"
CONTESTS = HERE / "games" / "contests.json"


GIVEN, ONE_AT_A_TIME = set(), threading.Lock()


def port():
    """A free port that nobody here got before. It is free again until its server starts, so the system may name it twice."""
    with ONE_AT_A_TIME:
        while True:
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                at = s.getsockname()[1]
            if at not in GIVEN:
                GIVEN.add(at)
                return at


class Realm:
    def __init__(self, name, *roles, betting=4, roles_later=(), game=GAME, quests_name="quests", rounds=None):
        self.dir = WORK / name
        self.dir.mkdir()
        self.mqtt, self.nats, self.door = port(), port(), port()
        self.alive = {}
        # Everybody may listen, and only bank and world may speak.
        subprocess.run(["mosquitto_passwd", "-c", "-b", self.dir / "passwords", "taram", PASSWORD], check=True, stderr=subprocess.DEVNULL)
        (self.dir / "mosquitto.conf").write_text(f"listener {self.mqtt} 127.0.0.1\nallow_anonymous true\npassword_file {self.dir / 'passwords'}\nacl_file {HERE / 'tools' / 'mosquitto.acl'}\nuser {getpass.getuser()}\n")
        # The accounts as they are for everybody, and one more that may do anything, for what these scripts look at and break.
        conf = (HERE / "tools" / "nats.conf").read_text()
        assert conf.count("  users: [\n") == 1
        conf = re.sub(r"(give\.|goods\.|quests-)quests", rf"\1{quests_name}", conf)
        (self.dir / "nats.conf").write_text(conf.replace("  users: [\n", f"  users: [\n    {{ user: script, password: {PASSWORDS} }}\n"))
        # The address with the password is in the environment of each program.
        m, n = f"127.0.0.1:{self.mqtt}", "-"
        self.how = {
            "mosquitto": [MOSQUITTO, "-c", self.dir / "mosquitto.conf"],
            "nats": [NATS, "-c", self.dir / "nats.conf", "-p", self.nats],
            "bank": [PROGRAM, "bank", m, n, game, self.dir / "vault"],
            "world": [PROGRAM, "world", m, n, game, self.dir / "map.json"],
            "gate": [PROGRAM, "gate", n, self.door, self.dir / "secret"],
            "derby": [PROGRAM, "derby", n, HERE / "model" / "win.txt", betting],
            "merchant": [PROGRAM, "merchant", n, STALL],
            "quests": [PROGRAM, "quests", n, game, QUESTS, self.dir / "diaries"],
            "prices": [PROGRAM, "prices", n, game, self.dir / "prices"],
        }
        # The contests of the game take hours. With `rounds` they take so many seconds.
        self.contests = CONTESTS
        if rounds:
            self.contests, book = self.dir / "contests.json", json.loads(CONTESTS.read_text())
            book["contests"].append({"name": "carpenters", "title": "Saw the most planks", "deed": "Make", "good": "plank", "prizes": [15]})
            for x in book["contests"]: x["every_s"], x["from_s"] = rounds, 3
            self.contests.write_text(json.dumps(book))
        self.how["contests"] = [PROGRAM, "contests", n, game, self.contests, self.dir / "contests"]
        self.tried = set()
        self.roles, self.ears = roles or ("bank", "world", "gate"), None
        self.later = roles_later

    def __enter__(self):
        try:
            self.start("mosquitto"), self.start("nats")
            for p in (self.mqtt, self.nats): self.until(lambda: self.open(p), "a server")
            if self.later: self.ears = Ears(self)
            for r in self.roles + self.later: self.start(r)
            # A budget may come before or after the program that waits for it.
            for r, path in (("merchant", STALL), ("quests", QUESTS), ("contests", self.contests)):
                if r in self.roles + self.later: self.grant(path)
            for r in self.roles + self.later: self.until(lambda: f"{r}: open" in self.log(r), r)
        except BaseException: self.__exit__(); raise
        return self

    def __exit__(self, *_):
        if self.ears: self.ears.over = True
        for p in self.alive.values(): p.kill()
        for p in self.alive.values(): p.wait()
        # A program that lacks a permission says little about it: it waits for an answer that never comes.
        if _ and not _[0]: assert not (missing := self.denied()), f"tools/nats.conf is too narrow: {missing}"

    def start(self, name):
        with open(self.dir / f"{name}.log", "a") as log:
            self.alive[name] = subprocess.Popen([str(a) for a in self.how[name]], stdout=log, stderr=log, cwd=HERE, env=self.env(name))

    def at(self, who): return f"nats://{who}:{PASSWORDS}@127.0.0.1:{self.nats}"

    def env(self, who):
        """Everybody gets the password of their own account, and only the server gets all of them."""
        if who == "nats": return {**os.environ, "NATS_STORE": str(self.dir / "js"), **{f"{a.upper()}_PASSWORD": PASSWORDS for a in ACCOUNTS}}
        return {**os.environ, "NATS_URL": self.at(who), "MQTT_USER": "taram", "MQTT_PASSWORD": PASSWORD}

    def program(self, *what, wait=20):
        """What the owner says at the keyboard."""
        return subprocess.run([PROGRAM, *(str(w) for w in what)], capture_output=True, text=True, timeout=wait, env=self.env("owner"))

    def denied(self):
        """What the server did not let our own programs do. `tried` has the lines on which a script tried it.

        An answer may only go out on the line on which the question came in. If NATS died in between it is refused, and whoever asked asks
        again with the same id. That is no permission that is missing."""
        if "nats" not in self.alive: return set()
        return {(who, subject) for cid, who, subject in re.findall(r'cid:(\d+) .*Violation - User "(\w+)".*Subject "([^"]+)"', self.log("nats")) if cid not in self.tried and not subject.startswith("_INBOX.")}

    def grant(self, path):
        r = self.program("grant", "-", path, wait=60)
        assert r.returncode == 0, r.stderr

    def log(self, name): return (self.dir / f"{name}.log").read_text()

    def kill(self, name):
        self.alive[name].kill()
        self.alive[name].wait()

    def son(self, name): return int(re.findall(rf"{name}, life \d+, pid (\d+)", self.log(name))[-1])

    def kill_son(self, name, how=9):
        """Kills only the son, and waits until his father has another one at work."""
        n = self.log(name).count(f"{name}: open")
        os.kill(self.son(name), how)
        self.until(lambda: self.log(name).count(f"{name}: open") > n, f"another {name}")

    @staticmethod
    def open(p):
        try: return socket.create_connection(("127.0.0.1", p), 1).close() is None
        except OSError: return False

    def until(self, good, what, patience=30):
        end = time.time() + patience
        while time.time() < end:
            try:
                if good(): return
            except (OSError, urllib.error.URLError, LookupError): pass
            time.sleep(0.05)
        logs = "\n".join(f"--- {r}\n{self.log(r)[-800:]}" for r in self.alive if r not in ("nats", "mosquitto"))
        raise AssertionError(f"waited in vain for {what}:\n{logs}")

    def ask(self, whom, what):
        """What a game's own program could ask."""
        r = self.program("ask", "-", whom, json.dumps(what))
        assert r.stdout, r.stderr
        # Above the status there may be a line about why there was no answer, such as while the bank begins.
        return int(r.stderr.splitlines()[-1]), json.loads(r.stdout)

    def http(self, path, body=None, key=None, headers=None):
        h = {"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {}), **(headers or {})}
        raw = body if isinstance(body, bytes) else json.dumps(body).encode() if body is not None else None
        try:
            with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{self.door}{path}", raw, h), timeout=10) as r: return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            text = e.read()
            return e.code, json.loads(text) if text.startswith((b"{", b"[")) else text.decode()

    def audit(self):
        code, a = self.ask("bank", "Audit")
        assert code == 200 and a["ok"] and a["coins"] == a["supply"], a
        return a

    def rich(self, who, coins=0, **goods):
        code, w = self.ask("bank", {"Give": {"gift": {"who": who, "id": f"start-{who}", "coins": coins, "goods": [{"good": g, "n": n} for g, n in goods.items()]}}})
        assert code == 200, w


def subject_of(whom, what):
    """Where this has to be asked: what `rights.blood` says, written a second time."""
    kind, x = (what, {}) if isinstance(what, str) else next(iter(what.items()))
    family = lambda name: name.split("-")[0]
    if whom == "taram.world": return f"{whom}." + (f"do.{x['who']}" if kind == "Do" else f"thing.{family(x['name'])}" if kind in ("Put", "Go", "Remove") else "look")
    if kind == "Rekey": return f"{whom}.key.{x['who']}"
    if kind in ("Join", "Do", "Me", "Charge"): return f"{whom}.{kind.lower()}.{x['who']}"
    if kind in ("Open", "Result"): return f"{whom}.wager.{family(x['id'])}"
    if kind == "Give": return f"{whom}.{'goods' if x['gift'].get('goods') else 'give'}.{x['gift'].get('budget') or '_'}"
    if kind == "Fund": return f"{whom}.fund.{x['name']}"
    return f"{whom}.{kind.lower() if kind in ('Audit', 'Backup') else 'look'}"


class Line:
    """Just enough NATS to ask many things at once, or to listen."""
    def __init__(self, realm, subject, who="script"):
        self.s = socket.create_connection(("127.0.0.1", realm.nats), 5)
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        # What the server forbids goes into `refused`.
        self.rest, self.n, self.refused = b"", 0, []
        login = json.dumps({"verbose": False, "pedantic": False, "headers": True, "user": who, "pass": PASSWORDS})
        self.s.sendall(b"CONNECT %s\r\nSUB %s 1\r\nPING\r\n" % (login.encode(), subject.encode()))
        while b"PONG\r\n" not in self.rest: self.rest += self.s.recv(65536)
        self.cid = str(json.loads(self.rest[5:self.rest.find(b"\r\n")])["client_id"])
        self.rest = b""

    def ask(self, subject, what, to="in"):
        """Two lines that are open at the same time need answers in two places, or each hears those of the other."""
        self.n += 1
        if subject in ("taram.bank", "taram.world"): subject = subject_of(subject, what)
        raw = json.dumps(what).encode()
        self.s.sendall(b"PUB %s %s.%d %d\r\n%s\r\n" % (subject.encode(), to.encode(), self.n, len(raw), raw))
        return self.n

    def heard(self, wait):
        """What has come, as (subject, JSON), after `wait` seconds at most. A PING or half a message is no answer."""
        end, out = time.monotonic() + wait, []
        while not out and (left := end - time.monotonic()) > 0: out = self.some(left)
        return out

    def some(self, wait):
        out = []
        self.s.settimeout(wait)
        try: self.rest += self.s.recv(1 << 20)
        except TimeoutError: return out
        while (end := self.rest.find(b"\r\n")) >= 0:
            head = self.rest[:end].split()
            if head[0] == b"PING":
                self.s.sendall(b"PONG\r\n")
                self.rest = self.rest[end + 2:]
                continue
            if head[0] == b"-ERR" and b"Permissions" in head[1]:
                self.refused.append(self.rest[:end].decode())
                self.rest = self.rest[end + 2:]
                continue
            assert head[0] in (b"MSG", b"HMSG"), self.rest[:200]
            size, skip = int(head[-1]), int(head[-2]) if head[0] == b"HMSG" else 0
            if len(self.rest) < end + 4 + size: break
            out.append((head[1].decode(), json.loads(self.rest[end + 2 + skip:end + 2 + size])))
            self.rest = self.rest[end + 4 + size:]
        return out


class Ears(threading.Thread):
    """Hears all news as it is said, with what is said twice."""
    def __init__(self, realm):
        super().__init__(daemon=True)
        self.line, self.all, self.over = Line(realm, "taram.news.*"), [], False
        self.start()

    def run(self):
        while not self.over: self.all += [x for _, x in self.line.heard(0.2)]

    def news(self):
        """Every fact once, with its time. None may be missing, and one that came again must be the same."""
        seen = {}
        for x in self.all: assert seen.setdefault(x["n"], x) == x, (seen[x["n"]], x)
        assert sorted(seen) == list(range(1, len(seen) + 1)), f"{len(seen)} facts, and the last is {max(seen)}"
        return [seen[n] for n in sorted(seen)]

    def facts(self): return [next(iter(x["fact"].items())) for x in self.news()]


class Player:
    def __init__(self, realm, name):
        self.realm, self.name, self.count, self.done, self.ended = realm, name, 0, [], []
        self.claim = f"the secret of {name} is long"
        self.key = self.sure("/join", {"name": name, "claim": self.claim}, None)[1]["key"]

    def sure(self, path, body, key, patience=60):
        """Asks again with the same id until there is a real answer, as every client has to."""
        end = time.time() + patience
        while time.time() < end:
            try:
                code, said = self.realm.http(path, body, key)
                if code not in (429, 502, 503, 504): return code, said
            except OSError: pass
            time.sleep(0.1)
        raise AssertionError(f"{self.name} got no answer to {body}")

    def act(self, act, **what):
        self.count += 1
        body = {"act": act, "id": f"{self.name}-{self.count}", **what}
        code, said = self.sure(f"/act/{act}", body, self.key)
        self.done.append((act, body, code, said))
        return code, said

    def me(self): return self.sure("/me", None, self.key)[1]

    def new_key(self):
        """Ends the key and takes the next one, through whatever happens."""
        old = self.key
        code, said = self.sure("/key", {"name": self.name, "claim": self.claim, "key": old}, None)
        assert code == 200 and said["key"] != old, (code, said)
        self.key = said["key"]
        self.ended.append(old)

    def goods(self): return {s["good"]: s["n"] for s in self.me()["goods"] if s["n"]}


def a_day():
    """One player does everything once."""
    with Realm("a_day") as r:
        ana, bob = Player(r, "ana"), Player(r, "bob")
        assert ana.me()["coins"] == 200 and ana.me()["goods"] == []
        assert ana.act("gather", x=52, y=46, n=5)[0] == 409, "too far"
        code, going = ana.act("walk", x=52, y=46)
        assert code == 202 and going["to_x"] == 52500
        r.until(lambda: ana.act("gather", x=52, y=46, n=5)[0] == 200, "wood")
        r.until(lambda: ana.goods() == {"wood": 5}, "wood in the bank")
        assert ana.act("make", recipe="saw", n=2) [0] in (200, 202)
        r.until(lambda: ana.goods() == {"wood": 1, "plank": 6}, "planks")
        assert ana.act("sell", good="plank", n=6, price=10)[0] in (200, 202)
        code, board = r.http("/market/plank")
        assert board["asks"] == [{"price": 10, "n": 6}], board
        assert bob.act("buy", good="plank", n=4, price=12)[0] in (200, 202)
        assert bob.goods() == {"plank": 4} and bob.me()["coins"] == 160 and ana.me()["coins"] == 200 - 2 + 40
        code, scene = r.http("/region/1/1")
        assert {b["name"] for b in scene["bodies"]} == {"ana"} and scene["patches"], scene
        r.audit()
        return "gathered, sawed, sold to another player at the seller's price, and the audit is right"


def works():
    """Something that takes an hour, through the deaths of the bank, until its owner takes it back."""
    with Realm("works", "bank", "world", "gate") as r:
        ana = Player(r, "ana")
        r.rich("ana", wood=12)
        before = ana.me()
        for n in (1, 2): assert ana.act("make", recipe="kiln", n=n)[0] == 202
        def there():
            me = ana.me()
            assert [(x["recipe"], x["n"], x["gives"], x["due"] - x["since"]) for x in me["works"]] == [("kiln", n, [{"good": "plank", "n": 8 * n}], 3_600_000) for n in (1, 2)], me
            assert me["making"] == 2 and me["coins"] == before["coins"] - 6 and sorted_goods(me) == [] and all(3_480_000 < x.pop("left") <= 3_600_000 for x in me["works"]), me
            return me["works"]
        first = there()
        r.audit()
        r.kill_son("bank")
        assert there() == first
        # A yes, and at once the end. The next bank has to know both: that it is stopped, and that all of it came back.
        assert ana.act("stop", order=first[1]["id"])[0] == 200
        r.kill_son("bank")
        me = ana.me()
        assert [x["id"] for x in me["works"]] == [first[0]["id"]] and ana.goods() == {"wood": 8} and me["coins"] == before["coins"] - 2, me
        assert ana.act("stop", order=first[1]["id"])[0] == 409 and ana.act("stop", order="never")[0] == 409
        assert ana.sure("/act/stop", ana.done[-3][1], ana.key)[0] == 200
        assert ana.act("make", recipe="saw", n=1)[0] == 202
        r.until(lambda: ana.goods() == {"wood": 6, "plank": 3}, "the saw, which is ready before the kiln")
        assert ana.act("stop", order=first[0]["id"])[0] == 200
        me = ana.me()
        assert ana.goods() == {"wood": 10, "plank": 3} and me["coins"] == before["coins"] - 1 and me["works"] == [] and me["making"] == 0, me
        r.audit()
        return "an hour of work was there after each death of the bank, and what was taken back came back whole and once"


def auctions():
    """Two bid for the same thing, and the bank is dead when the time is over."""
    with Realm("auctions", "bank", "world", "gate") as r:
        ana, bob, cat = Player(r, "ana"), Player(r, "bob"), Player(r, "cat")
        topics = r.dir / "mqtt.txt"
        ears = subprocess.Popen(["mosquitto_sub", "-p", str(r.mqtt), "-t", "taram/#", "-v"], stdout=open(topics, "w"))
        try:
            r.rich("ana", wood=12)
            for p in (bob, cat): r.rich(p.name, 100)
            assert ana.act("auction", good="wood", n=5, price=20, seconds=5)[0] == 409 and ana.act("auction", good="gold", n=5, price=20, seconds=20)[0] == 404
            assert ana.act("auction", good="wood", n=5, price=20, seconds=12)[0] == 202 and ana.goods() == {"wood": 7}
            code, said = r.http("/auctions/wood")
            x = said["lots"][0]
            assert code == 200 and len(said["lots"]) == 1 and (x["seller"], x["n"], x["best"], x["next"], x["bids"]) == ("ana", 5, 0, 20, 0), said
            assert r.http("/auctions/gold")[0] == 404 and bob.act("bid", good="wood", lot=99, price=20)[0] == 409
            # The coins for coming are not for auctions: bob has 300, and 100 of them are free.
            assert bob.act("bid", good="wood", lot=x["lot"], price=101)[0] == 409 and bob.act("bid", good="wood", lot=x["lot"], price=40)[0] == 202
            assert bob.me()["coins"] == 260 and cat.act("bid", good="wood", lot=x["lot"], price=41)[0] == 409
            r.audit()
            # A yes, and at once the end. The next bank has to know who leads, and that the other one has their coins back.
            assert cat.act("bid", good="wood", lot=x["lot"], price=42)[0] == 202
            r.kill_son("bank")
            r.until(lambda: bob.me()["coins"] == 300 and cat.me()["coins"] == 258, "the coins of whoever was outbid")
            # The same command again is the same bid.
            assert cat.sure("/act/bid", cat.done[-1][1], cat.key)[0] == 202 and cat.me()["coins"] == 258
            r.until(lambda: '"best":42' in topics.read_text(), "the best bid over MQTT")
            r.alive["bank"].kill(), r.alive["bank"].wait()
            time.sleep(14)
            r.start("bank")
            r.until(lambda: cat.goods() == {"wood": 5}, "the wood")
            assert ana.me()["coins"] == 242 and r.http("/auctions/wood")[1]["lots"] == [] and cat.sure("/act/bid", cat.done[-1][1], cat.key)[0] == 200
            assert "cat" not in "".join(t for t in topics.read_text().splitlines() if t.startswith("taram/auction/")), "who bids is nobody's business"
            r.audit()
        finally: ears.kill(), ears.wait()
        return "the best bid got the wood although the bank was dead when the time ran out, and whoever was outbid had their coins back at once"


def accounts():
    """Every account tries everything. What it may is written down here a second time, so that a slip in nats.conf does not pass."""
    gift = lambda budget, *goods: {"Give": {"gift": {"who": "ana", "id": f"try-{budget}", "coins": 1, "goods": list(goods), "budget": budget}}}
    wood, command = {"good": "wood", "n": 1}, {"id": "try", "act": "cancel", "good": "wood", "order": "none"}
    bank = {
        "join ana": {"Join": {"who": "ana", "claim": "x"}}, "do ana": {"Do": {"who": "ana", "command": command}}, "me ana": {"Me": {"who": "ana"}}, "key ana": {"Rekey": {"who": "ana", "claim": "x", "turn": 0}},
        "do merchant": {"Do": {"who": "merchant", "command": command}}, "me merchant": {"Me": {"who": "merchant"}}, "look": "Wagers",
        "race": {"Open": {"id": "race-1", "title": "", "picks": [], "closes": 0, "due": 0}}, "a result": {"Result": {"id": "race-1", "winner": 0}},
        "another wager": {"Result": {"id": "final", "winner": 0}}, "give": gift(""), "give quests": gift("quests"), "give merchant": gift("merchant"), "give contests": gift("contests"), "goods contests": gift("contests", wood),
        "goods": gift("", wood), "goods quests": gift("quests", wood), "goods merchant": gift("merchant", wood),
        "fund quests": {"Fund": {"name": "quests", "total": 100001}}, "fund merchant": {"Fund": {"name": "merchant", "total": 20001}}, "fund contests": {"Fund": {"name": "contests", "total": 100001}},
        "charge ana": {"Charge": {"who": "ana", "id": "try", "coins": 1, "goods": []}}, "audit": "Audit", "backup": {"Backup": {"name": "Bad name"}},
    }
    world = {
        "walk ana": {"Do": {"who": "ana", "command": {"id": "w", "act": "walk", "x": 1, "y": 1}}}, "look around": {"See": {"x": 0, "y": 0}},
        "lane": {"Remove": {"name": "lane-9"}}, "dragon": {"Remove": {"name": "dragon"}},
    }
    # Publishing where only a program of ours may, and calls to JetStream that would break something.
    raw = {
        "found": "taram.found", "news": "taram.news.sold", "seen": "taram.seen.came", "answer": "_INBOX.anybody", "no news": "$JS.API.STREAM.DELETE.TARAM_NEWS", "no finds": "$JS.API.STREAM.PURGE.TARAM",
        "no quests": "$JS.API.CONSUMER.DELETE.TARAM_NEWS.quests-quests", "no contests": "$JS.API.CONSUMER.DELETE.TARAM_NEWS.contests-contests", "contests look": "taram.contests.look", "contests backup": "taram.contests.backup", "a finder": "$JS.API.CONSUMER.MSG.NEXT.TARAM.bank", "quests look": "taram.quests.look", "quests backup": "taram.quests.backup", "prices look": "taram.prices.look", "prices backup": "taram.prices.backup", "prices book": "taram.prices.book",
    }
    ears = {"bank": "taram.bank.>", "world": "taram.world.>", "quests": "taram.quests.*", "contests": "taram.contests.*", "prices": "taram.prices.*", "news": "taram.news.*", "all": ">"}
    may = {
        "bank": {"news", "a finder"}, "world": {"found", "seen"},
        "gate": {"join ana", "do ana", "me ana", "key ana", "do merchant", "me merchant", "look", "walk ana", "look around", "quests look", "contests look", "prices look"},
        "derby": {"look around", "lane", "race", "a result"}, "merchant": {"look", "do merchant", "me merchant", "give merchant"},
        "quests": {"look", "give quests", "goods quests"}, "contests": {"look", "give contests", "no contests"}, "prices": set(),
        "owner": {*bank, *world, "no news", "quests look", "quests backup", "contests look", "contests backup", "prices look", "prices backup", "prices book"},
    }
    assert set(may) == set(ACCOUNTS)
    # Neither quests, contests nor prices are at work, or what is said in their names would get to them.
    with Realm("accounts", "bank", "world", "gate", "merchant", "derby") as r:
        r.grant(QUESTS)
        ana, tried = Player(r, "ana"), 0
        supply = r.audit()["supply"]
        def refuses(who, listen, send):
            line = Line(r, listen, who)
            r.tried.add(line.cid)
            line.s.sendall(send + b"PING\r\n")
            # The server says no before it answers the PING.
            got = b""
            while b"PONG\r\n" not in got: got += line.s.recv(65536)
            line.s.close()
            return b"Permissions Violation" in got
        # The owner comes last: what they may do is real, and deletes the news.
        for who in ACCOUNTS:
            for name, subject in [(n, subject_of("taram.bank", x)) for n, x in bank.items()] + [(n, subject_of("taram.world", x)) for n, x in world.items()] + list(raw.items()):
                if (who, name) == ("owner", "no news"): continue
                # Only a no from the server counts here, so what is said makes no sense to anybody.
                refused = refuses(who, "_INBOX.x", b"PUB %s 1\r\n?\r\n" % subject.encode())
                assert refused == (name not in may[who]), f"{who} {'may not' if refused else 'may'}: {name}, {subject}"
                tried += 1
            for name, subject in ears.items():
                refused = refuses(who, "_INBOX.x", b"SUB %s 2\r\n" % subject.encode())
                assert refused == (name != who), f"{who} {'may not' if refused else 'may'} listen to {subject}"
                tried += 1
        # Whoever has no account or a wrong password does not get in.
        for login in ({}, {"user": "merchant", "pass": "wrong"}):
            with socket.create_connection(("127.0.0.1", r.nats), 5) as s:
                s.sendall(b"CONNECT %s\r\nPING\r\n" % json.dumps({"verbose": False, **login}).encode())
                got = b""
                while more := s.recv(4096): got += more
                assert b"Authorization Violation" in got and b"PONG" not in got, got
        # A subject that one may use, and a request that belongs to another. The bank and the world look at both.
        lies = [("merchant", f"taram.bank.{at}.merchant", x) for at in ("do", "me", "give") for x in bank.values() if subject_of("taram.bank", x) != f"taram.bank.{at}.merchant"]
        lies += [("derby", "taram.bank.wager.race", x) for x in bank.values() if subject_of("taram.bank", x) != "taram.bank.wager.race"]
        lies += [("derby", "taram.world.thing.lane", x) for n, x in world.items() if n != "lane"] + [("quests", "taram.bank.give.quests", gift("quests", wood)), ("quests", "taram.bank.give.quests", gift("merchant")), ("contests", "taram.bank.give.contests", gift("contests", wood)), ("contests", "taram.bank.give.contests", gift("quests"))]
        coins = ana.me()["coins"]
        for who, subject, what in lies:
            line = Line(r, "_INBOX.lies.*", who)
            raw_json = json.dumps(what).encode()
            line.s.sendall(b"PUB %s _INBOX.lies.1 %d\r\n%s\r\n" % (subject.encode(), len(raw_json), raw_json))
            got = line.heard(5)
            assert got and got[0][1]["status"] == 403, (who, subject, what, got)
            line.s.close()
        assert ana.me()["coins"] == coins and ana.goods() == {} and r.audit()["supply"] == supply
        # What is allowed works, up to the end of the budget and not one coin beyond.
        assert r.ask("bank", {"Budget": {"name": "merchant"}})[1]["coins"] == 10000
        # A password goes nowhere else.
        far = subprocess.run([PROGRAM, "ask", "nats://owner:secret@192.0.2.1:4222", "bank", '"Audit"'], capture_output=True, text=True, timeout=5)
        assert far.returncode == 2 and "only to a server on this machine" in far.stderr and "secret" not in far.stderr, far
        # The same grant again brings nothing.
        r.grant(STALL)
        assert r.ask("bank", {"Budget": {"name": "merchant"}})[1] == {"name": "merchant", "granted": 20000, "coins": 10000}
        for x in ("bank", "world", "gate", "merchant", "derby"): assert r.log(x).count(": open") == 1, f"{x} died"
        r.audit()
        return f"nine accounts tried {tried} things, and could do what they are for and nothing else; {len(lies)} requests under a subject for something else were refused"


def strangers():
    with Realm("strangers") as r:
        ana = Player(r, "ana")
        good = {"id": "x1", "good": "wood", "n": 1, "price": 1}
        bad_key = ana.key[:-1] + ("0" if ana.key[-1] != "0" else "1")
        for want, path, body, key, headers in (
            (401, "/act/buy", good, None, None), (401, "/act/buy", good, bad_key, None), (401, "/me", None, ana.key.replace("ana", "bob"), None),
            (415, "/act/buy", good, ana.key, {"Content-Type": "text/plain"}), (404, "/nothing", None, ana.key, None), (405, "/join", None, None, None),
            (400, "/act/buy", b"{", ana.key, None), (400, "/act/fly", good, ana.key, None), (404, "/act/buy", {**good, "good": "gold"}, ana.key, None),
            (400, "/act/buy", {**good, "id": "../x"}, ana.key, None), (404, "/act/bet", {"id": "b", "wager": "none", "stake": 1}, ana.key, None),
            (400, "/act/buy", {**good, "n": -1}, ana.key, None), (400, "/act/walk", {"x": 2**64 - 1, "y": 0}, ana.key, None), (400, "/act/gather", {"id": "g", "x": 2**63, "y": 2**63}, ana.key, None),
            (409, "/act/buy", {**good, "id": "x2", "n": 2**63, "price": 2**63}, ana.key, None), (409, "/act/buy", {**good, "id": "x3", "n": 0}, ana.key, None),
            (409, "/join", {"name": "ana", "claim": "another secret that is long"}, None, None), (400, "/join", {"name": "ana", "claim": "short"}, None, None),
            (400, "/join", {"name": "Ana/../x", "claim": "a secret that is long enough"}, None, None), (400, "/join", {"name": "thing:lane-1", "claim": "a secret that is long enough"}, None, None),
            (404, "/region/99/0", None, None, None), (404, "/region/x/0", None, None, None), (404, "/market/gold", None, None, None),
        ):
            got = r.http(path, body, key, headers)
            assert got[0] == want, (got, want, path, body)
        try: big = r.http("/act/buy", b"[" * 100_000, ana.key)[0]
        except OSError: big = 413
        assert big == 413, big
        # The same secret gives the same key, so a lost answer to `join` locks nobody out.
        assert r.http("/join", {"name": "ana", "claim": ana.claim})[1]["key"] == ana.key
        assert ana.me()["coins"] == 200, "a second welcome"
        # What only programs may ask does not come through the gate.
        for body in ("Audit", {"Give": {"gift": {"who": "ana", "id": "x", "coins": 5}}}): assert r.http("/act/Give", body if isinstance(body, dict) else {}, ana.key)[0] == 400
        # Programs that send nonsense get a no, and nobody dies of it.
        for whom in ("bank", "world"): assert r.ask(whom, {"Nonsense": {}})[0] == 400
        with socket.create_connection(("127.0.0.1", r.nats), 5) as s:
            s.recv(4096)
            login = json.dumps({"verbose": False, "user": "script", "pass": PASSWORDS})
            s.sendall(b"CONNECT %s\r\nPUB taram.found 3\r\n{}}\r\nPUB taram.bank.audit 2\r\n\xff\xff\r\nPING\r\n" % login.encode())
            while b"PONG" not in s.recv(4096): pass
        r.until(lambda: "makes no sense" in r.log("bank"), "a refused gift")
        r.audit()
        assert all(r.log(x).count(": open") == 1 for x in ("bank", "world", "gate")), "somebody died"
        assert (r.dir / "secret").stat().st_mode & 0o777 == 0o600
        # Somebody who comes too often.
        said = [r.http("/join", {"name": f"many-{n}", "claim": "a secret that is long enough"})[0] for n in range(40)]
        assert set(said) == {200, 429} and said.count(200) < 30, said
        return f"no for everybody without a key and for 20 kinds of nonsense, and of 40 newcomers at once {said.count(200)} were let in"


def keys():
    """A thief has somebody's key. After one call of the owner it is good for nothing, and the owner has all that they had."""
    with Realm("keys") as r:
        ana, bob, other = Player(r, "ana"), Player(r, "bob"), port()
        r.how["gate"][3], first = other, r.door
        r.alive["first gate"] = r.alive["gate"]
        r.start("gate")
        r.until(lambda: r.log("gate").count("gate: open") == 2, "a second gate")
        def there(*what):
            """Asks the other gate, which has changed no key."""
            r.door = other
            try: return r.http(*what)[0]
            finally: r.door = first
        r.rich("ana", 50, wood=10)
        ana.act("walk", x=52, y=46)
        r.until(lambda: ana.act("gather", x=52, y=46, n=1)[0] == 200, "wood")
        r.until(lambda: ana.goods() == {"wood": 11}, "wood in the bank")
        had, stolen, n = ana.me(), ana.key, 0
        buy = lambda: {"id": f"theft-{n}", "good": "wood", "n": 1, "price": 1}
        def tries(key, http=r.http):
            """Whatever a key is for. A command that got through has another answer than 401."""
            nonlocal n
            out = []
            for path, body in (("/me", None), ("/quests", None), ("/act/buy", buy()), ("/act/pay", {"id": f"pay-{n}", "to": "bob", "coins": 1}), ("/act/walk", {"x": 60, "y": 50}), ("/act/gather", {"id": f"pick-{n}", "x": 52, "y": 46})):
                n += 1
                out.append(http(path, body, key)[0])
            return out
        # A thief can do what the owner can, but not take the key away from them: the claim is not in it.
        assert there("/act/walk", {"x": 52, "y": 46}, stolen) == 202
        for claim in ("a guess of some thief", ana.claim + "!"): assert r.http("/key", {"name": "ana", "claim": claim, "key": stolen})[0] == 403
        for body in ({"name": "ana", "claim": ana.claim, "key": bob.key}, {"name": "bob", "claim": bob.claim, "key": stolen}, {"name": "ana", "claim": ana.claim, "key": stolen[:-1]}, {"name": "ana", "claim": ana.claim}):
            assert r.http("/key", body)[0] == 400, body
        assert ana.me() == had
        ana.new_key()
        # At once, at the gate that changed it, and for all that goes to the bank at every gate.
        assert set(tries(stolen)) == {401}
        assert [there("/me", None, stolen), there("/act/buy", buy(), stolen)] == [401, 401]
        since = time.time()
        r.until(lambda: there("/act/walk", {"x": 52, "y": 46}, stolen) == 401, "a second gate that has heard of it", 5)
        late = time.time() - since
        assert ana.me() == had and bob.me()["coins"] == 200
        # Asked again it ends nothing more, `join` gives the good one, and no made-up number helps.
        for _ in range(2): assert r.http("/key", {"name": "ana", "claim": ana.claim, "key": stolen}) == (200, {"name": "ana", "key": ana.key})
        assert r.http("/join", {"name": "ana", "claim": ana.claim})[1]["key"] == ana.key
        name, turn, seal = ana.key.split(".")
        assert turn == "1"
        for key in (f"{name}.{seal}", f"{name}.0.{seal}", f"{name}.2.{seal}", f"{name}.01.{seal}", f"{name}.0.{stolen.split('.')[1]}", f"{name}.{turn}.{seal}.", f"{name}.99999999999999999999999.{seal}", "..", "."): assert r.http("/me", None, key)[0] == 401, key
        # A thief who keeps on asking uses up nothing of the owner.
        assert {r.http("/act/buy", buy(), stolen)[0] for _ in range(80)} == {401, 429}
        assert r.http("/me", None, ana.key)[0] == 200 and r.http("/act/buy", {"id": "mine", "good": "wood", "n": 1, "price": 1}, ana.key)[0] == 202
        assert ana.act("cancel", good="wood", order="mine")[0] in (200, 202)
        # A new life of the bank and of the gate knows it as well. Without a bank, the gate goes by what it last heard, and does not guess.
        r.kill_son("bank")
        assert set(tries(stolen)) <= {401, 429} and ana.me()["coins"] == had["coins"]
        assert r.http("/act/walk", {"x": 52, "y": 46}, ana.key)[0] == 202
        r.alive["bank"].terminate(), r.alive["bank"].wait(10)
        time.sleep(2.2)
        assert r.http("/act/walk", {"x": 52, "y": 46}, ana.key)[0] == 202 and r.http("/act/walk", {"x": 60, "y": 50}, stolen)[0] == 401
        assert r.http("/act/walk", {"x": 52, "y": 46}, bob.key)[0] == 503, "nobody has said yet whether that key is good"
        assert r.http("/key", {"name": "ana", "claim": ana.claim, "key": ana.key})[0] == 503
        r.start("bank")
        r.until(lambda: r.http("/me", None, ana.key)[0] == 200, "the bank")
        # Each new key is a write, so there are only so many.
        said = []
        for _ in range(8):
            code, got = r.http("/key", {"name": "ana", "claim": ana.claim, "key": ana.key})
            said.append(code)
            if code == 200: ana.key = got["key"]
        assert set(said) == {200, 429} and ana.me()["coins"] == had["coins"], said
        assert bob.act("walk", x=1, y=1)[0] == 202
        r.audit()
        return f"a stolen key was refused everywhere after one call, by another gate {late:.1f} s later for walking and at once for money. The owner kept name, coins and wood, and a thief without the claim could change nothing"


def idle(r, p, dice, stop, pause=0):
    """A player who does anything, for as long as it lasts."""
    while not stop.wait(pause):
        good = dice.choice(["wood", "plank", "stone"])
        if dice.random() < 0.01: p.new_key()
        match dice.randrange(12):
            case 10: p.act("auction", good=good, n=dice.randrange(1, 10), price=dice.randrange(1, 12), seconds=dice.randrange(10, 20))
            case 11:
                lots = p.sure(f"/auctions/{good}", None, None)[1]["lots"]
                if lots:
                    x = dice.choice(lots)
                    p.act("bid", good=good, lot=x["lot"], price=x["next"] + dice.randrange(-1, 5))
            case 0: p.act("walk", x=dice.randrange(128), y=dice.randrange(96))
            case 1 | 2: p.act("gather", x=52, y=46, n=dice.randrange(1, 6))
            case 3 | 4: p.act("buy", good=good, n=dice.randrange(1, 20), price=dice.randrange(1, 12))
            case 5: p.act("sell", good=good, n=dice.randrange(1, 20), price=dice.randrange(1, 12))
            case 6: p.act("make", recipe=dice.choice(["saw", "kiln"]), n=dice.randrange(1, 4))
            case 9:
                if works := p.me()["works"]: p.act("stop", order=dice.choice(works)["id"])
            case 8: p.act("pay", to=f"p{dice.randrange(24)}", coins=dice.randrange(1, 60))
            case 7:
                open_ones = [w for w in p.sure("/wagers", None, None)[1] if w["stage"] == "Open"]
                if open_ones: p.act("bet", wager=open_ones[-1]["id"], pick=dice.randrange(4), stake=dice.randrange(1, 30))
                orders = [b["id"] for a, b, c, _ in p.done if a in ("buy", "sell")]
                if orders: p.act("cancel", good=good, order=dice.choice(orders))


def killed():
    """A crowd plays while all programs die again and again. Then everything is counted."""
    with Realm("killed", "bank", "world", "gate", "derby", roles_later=("merchant", "quests", "contests", "prices"), rounds=10) as r:
        dice = random.Random(int(os.environ.get("SEED", "7")))
        crowd = [Player(r, f"p{n}") for n in range(24)]
        for p in crowd: r.rich(p.name, 1000, wood=100, plank=50, stone=50)
        stop, before = threading.Event(), r.audit()
        with concurrent.futures.ThreadPoolExecutor(len(crowd)) as pool:
            jobs = [pool.submit(idle, r, p, random.Random(dice.random()), stop) for p in crowd]
            # A father gives up after 5 deaths in a short time, which is what he is for.
            dead = ["bank"] * 5 + ["world"] * 4 + ["gate"] * 3 + ["derby"] * 2 + ["merchant"] * 3 + ["quests"] * 4 + ["contests"] * 4 + ["prices"] * 4
            dice.shuffle(dead)
            try:
                for who in dead:
                    time.sleep(dice.uniform(0.3, 2))
                    r.kill_son(who)
                    r.audit()
            finally: stop.set()
            for j in jobs: j.result()
        r.audit()
        story = ledger(r, crowd)
        again = once_more(r, crowd)
        n = sum(len(p.done) for p in crowd)
        kinds = {a for p in crowd for a, _, c, _ in p.done if c < 300}
        assert kinds >= {"walk", "gather", "buy", "sell", "make", "stop", "bet", "pay", "auction", "bid"}, kinds
        story += quest_book(r, crowd) + price_book(r) + contest_book(r)
        return f"{len(dead)} deaths ({', '.join(f'{dead.count(x)} {x}' for x in sorted(set(dead)))}), {n} commands of {len(crowd)} players, {again} of them sent again: not a coin and not a plank too many or too few. {story}"


def once_more(r, crowd):
    """Sends the last things that everybody sent once more. Nothing may happen a second time. And no key that ended has come back."""
    ended = [(p, k) for p in crowd for k in p.ended]
    assert ended and all(p.sure("/me", None, k)[0] == 401 for p, k in ended), "a key came back"
    then = {p.name: p.me() for p in crowd}
    money = r.audit()
    again = different = 0
    for p in crowd:
        for act, body, code, said in p.done[-25:]:
            if act == "walk" or act == "gather" and code != 200: continue
            now = p.sure(f"/act/{act}", body, p.key)
            again += 1
            if act != "gather" and now[0] not in (code, 200, 409, 410): different += 1
    quiet(r, crowd)
    for p in crowd:
        a, b = then[p.name], p.me()
        assert (a["coins"], sorted_goods(a), a["making"]) == (b["coins"], sorted_goods(b), b["making"]), (p.name, a, b)
    assert different == 0, f"{different} commands got another answer the second time"
    now = r.audit()
    assert now == money, (money, now)
    return again


def ledger(r, crowd):
    """The news alone has to tell the same story as the wallets."""
    for name in ("derby", "merchant"):
        r.alive[name].terminate()
        r.alive[name].wait(10)
    # A race without its derby would give the stakes back after two minutes, in the middle of the count. So somebody says how it ended.
    def over():
        waits = [w["id"] for w in r.http("/wagers")[1] if w["stage"] == "Open"]
        for id in waits: r.ask("bank", {"Result": {"id": id, "winner": 0}})
        return not waits
    r.until(over, "the end of the races", 20)
    # All stone out of the book. Not through the gate, which would take its time.
    line = Line(r, "in.*")
    back = [(p.name, body["id"]) for p in crowd for act, body, _, _ in p.done if act in ("buy", "sell") and body["good"] == "stone"]
    # The bank lets some 500 wait and no more, so a part of them at a time.
    for i in range(0, len(back), 100):
        n = sum(line.ask("taram.bank", {"Do": {"who": who, "command": {"id": f"back-{id}", "act": "cancel", "good": "stone", "order": id}}}) > 0 for who, id in back[i:i + 100])
        while n > 0:
            got = line.heard(5)
            assert got and all(x["status"] < 500 for _, x in got), (got, n)
            n -= len(got)
    quiet(r, crowd)
    facts = r.ears.facts()
    by = lambda kind: [f for k, f in facts if k == kind]
    # Nothing in the meadow takes stone, so all of it is found, given, bought or sold.
    for p in crowd:
        stone = sum(f["n"] for k in ("Found", "Given") for f in by(k) if f["who"] == p.name and f["good"] == "stone")
        stone += sum(f["n"] * ((f["buyer"] == p.name) - (f["seller"] == p.name)) for f in by("Sold") + by("Auctioned") if f["good"] == "stone")
        assert p.goods().get("stone", 0) == stone, (p.name, p.goods(), stone)
    # What somebody was told that they have picked is in the bank. It may be more: a yes can get lost, and then there is nothing left.
    for p in crowd:
        told, came = sum(a == "gather" and c == 200 and said["goods"][0]["good"] == "wood" for a, _, c, said in p.done), sum(f["who"] == p.name and f["good"] == "wood" for f in by("Found"))
        assert came >= told, f"{p.name} was told of {told} finds, and {came} came to the bank"
    # Each payment that was answered with a yes happened once, and no other.
    paid = sorted((f["who"], f["id"], f["to"], f["coins"]) for f in by("Paid"))
    assert paid and paid == sorted((p.name, b["id"], b["to"], b["coins"]) for p in crowd for a, b, c, _ in p.done if a == "pay" and c == 200), paid
    # Whoever sold something to the merchant got its present, and got it once.
    sellers = {f["seller"] for f in by("Sold") if f["buyer"] == "merchant"}
    hellos = [f["who"] for f in by("Rewarded") if f["budget"] == "merchant" and f["id"].startswith("hello")]
    # What was sold in its last second waits for its next life.
    assert len(set(hellos)) == len(hellos) and set(hellos) <= sellers and len(sellers - set(hellos)) <= 3, (sorted(sellers), sorted(hellos))
    line.ask("$JS.API.STREAM.INFO.TARAM_NEWS", {})
    while not (told := line.heard(5)): pass
    kept = told[0][1]["state"]["messages"]
    assert kept == len(facts), (kept, len(facts))
    budget = r.ask("bank", {"Budget": {"name": "merchant"}})[1]
    assert budget["granted"] == 20000 and budget["coins"] == 20000 - 10000 - 10 * len(hellos), (budget, len(hellos))
    trades = sum("merchant" in (f["buyer"], f["seller"]) for f in by("Sold"))
    assert trades, "nobody trades with the merchant"
    return f"{len(facts)} facts in the news without a gap or a double, and they add up to what is in the wallets; {len(paid)} payments among players happened once each; the merchant made {trades} trades and greeted {len(hellos)} once"


def quest_book(r, crowd):
    """What the quests have counted and paid has to be what the news says."""
    facts, book = r.ears.facts(), [q for q in json.loads(QUESTS.read_text())["quests"] if "every" not in q]
    want, paid = {}, set()
    def did(who, deed, good, n):
        mine = want.setdefault(who, {q["name"]: 0 for q in book})
        for q in [q for q in book if "after" not in q or mine[q["after"]] == next(x["n"] for x in book if x["name"] == q["after"])]:
            if q["deed"] == deed and q.get("good", good) == good: mine[q["name"]] = min(q["n"], mine[q["name"]] + n)
    for k, f in facts:
        if k == "Found": did(f["who"], "Find", f["good"], f["n"])
        if k == "Made":
            for s in f["goods"]: did(f["who"], "Make", s["good"], s["n"])
        if k == "Sold": did(f["seller"], "Sell", f["good"], f["n"]), did(f["buyer"], "Buy", f["good"], f["n"])
        if k == "Rewarded" and f["budget"] == "quests":
            assert (f["who"], f["id"]) not in paid, f
            paid.add((f["who"], f["id"]))
    for p in crowd:
        tasks = {t["name"]: t for t in p.sure("/quests", None, p.key)[1]}
        for q in book:
            t, have = tasks[q["name"]], want.get(p.name, {}).get(q["name"], 0)
            assert t["have"] == have and not t["owed"] and (t["state"] == "Done") == (have == q["n"]) == ((p.name, f"quest-{q['name']}-0") in paid), (p.name, t, have)
    done = sum(not id.startswith("quest-daily") for _, id in paid)
    assert done, "nobody did a quest"
    return f", and {done} quests were done and paid once each"


def judged(news, c, since, skip=("merchant",)):
    """What a contest should have come to, counted from the news by other code than ours: its prizes, its last round and its table."""
    of = lambda at: (at - c.get("from_s", 0) * 1000) // (c["every_s"] * 1000)
    best = lambda runs: sorted(((-n, at, who) for who, (n, at) in runs.items() if n > 0))
    runs, now, prizes, last = {}, of(since), [], None
    for x in news:
        if x["at"] < since or of(x["at"]) < now: continue
        if of(x["at"]) > now:
            won = [(who, f"contest-{c['name']}-{now}-{i + 1}", coins) for i, (coins, (_, _, who)) in enumerate(zip(c["prizes"], best(runs)))]
            last = {"ended": ((now + 1) * c["every_s"] + c.get("from_s", 0)) * 1000, "void": False, "winners": [{"who": who, "n": runs[who][0], "coins": coins} for who, _, coins in won]}
            prizes += won
            now, runs = of(x["at"]), {who: r for who, r in runs.items() if r[0] < 0}
        kind, f = next(iter(x["fact"].items()))
        moves = []
        if kind == "Found" and c["deed"] == "Find" and c.get("good", f["good"]) == f["good"]: moves = [(f["who"], f["n"])]
        if kind == "Made" and c["deed"] == "Make": moves = [(f["who"], sum(s["n"] for s in f["goods"] if c.get("good", s["good"]) == s["good"]))]
        if kind in ("Sold", "Auctioned") and c["deed"] == "Sell" and c["good"] == f["good"] and f["seller"] != f["buyer"]: moves = [(f["seller"], f["n"]), (f["buyer"], -f["n"])]
        for who, n in moves:
            if who in skip or not n: continue
            had, at = runs.get(who, (0, 0))
            runs[who] = had + n, x["n"] if n > 0 else at
    return prizes, last, [{"place": i + 1, "who": who, "n": -n} for i, (n, _, who) in enumerate(best(runs)[:10])]


def contest_book(r, patience=60):
    """Every prize has to be what the news says, and paid once."""
    book, end = json.loads(pathlib.Path(r.contests).read_text())["contests"], time.time() + patience
    while True:
        code, tables = r.http("/contests")
        news = r.ears.news()
        paid = sorted((f["who"], f["id"], f["coins"]) for x in news for k, f in x["fact"].items() if k == "Rewarded" and f["budget"] == "contests")
        if code == 200:
            want = [judged(news, c, next(t["since"] for t in tables if t["name"] == c["name"])) for c in book]
            good = paid == sorted(w for prizes, _, _ in want for w in prizes) and all((t["last"], t["best"]) == w[1:] for t, w in zip(tables, want))
            if good: break
        # A prize may still be on its way, and is news itself.
        assert time.time() < end, (code, tables, code == 200 and want, paid)
        time.sleep(0.5)
    assert paid, "nobody won anything"
    return f", and {len(paid)} prizes of contests went to who the news says, once each"


SPANS = {"minute": 60_000, "hour": 3_600_000, "day": 86_400_000}


def bars(news, good, long):
    """The bars of a good, counted from the news by other code than ours."""
    out = {}
    for x in news:
        f = x["fact"].get("Sold")
        if f and f["good"] == good: out.setdefault(x["at"] // long * long, []).append((f["price"], f["n"]))
    return [{"at": at, "open": s[0][0], "high": max(s)[0], "low": min(s)[0], "close": s[-1][0], "volume": sum(n for _, n in s)} for at, s in sorted(out.items())]


def same_prices(r, goods=("wood", "plank", "stone")):
    news = r.ears.news()
    return all(r.http(f"/prices/{g}/{s}") == (200, {"good": g, "span": s, "bars": bars(news, g, long)}) for g in goods for s, long in SPANS.items())


def tally(news):
    """What came in and went out for each day, thing and reason, counted from the news by other code than ours."""
    out = {}
    def put(x, what, why, came, went):
        if came or went:
            now = out.setdefault((time.strftime("%Y-%m-%d", time.gmtime(x["at"] // 1000)), what, why), [0, 0])
            now[0] += came; now[1] += went
    for x in news:
        kind, f = next(iter(x["fact"].items()))
        if kind == "Welcomed": put(x, "coins", "welcome", f["coins"], 0)
        if kind == "Rewarded": put(x, "coins", f"reward {f['budget']}".strip(), f["coins"], 0)
        if kind in ("Found", "Given"): put(x, f["good"], kind.lower(), f["n"], 0)
        if kind == "Ended": put(x, "coins", "wager", 0, f["kept"])
        if kind == "Made": put(x, "coins", "made", 0, f["fee"])
        if kind == "Charged": put(x, "coins", "charged", 0, f["coins"])
        for s in f["takes"] if kind == "Made" else f["goods"] if kind == "Charged" else (): put(x, s["good"], kind.lower(), 0, s["n"])
        for s in f["goods"] if kind == "Made" else (): put(x, s["good"], "made", s["n"], 0)
    return out


def read_book(r, days=31):
    """What `taram book` prints, and what it complains of."""
    p = r.program("book", "-", days)
    # Between two lives nobody answers, and whoever waits for the book asks again.
    if " 503 " in p.stderr: raise LookupError(p.stderr)
    assert p.returncode == 0, p
    head, *rows = [line.split("\t") for line in p.stdout.splitlines()]
    assert head == ["day", "what", "why", "came in", "went out"], head
    book = {tuple(x[:3]): [int(n) for n in x[3:]] for x in rows}
    assert len(book) == len(rows), rows
    return book, p.stderr


def same_book(r): return read_book(r) == (tally(r.ears.news()), "")


def book_and_bank(r):
    """The book has to be what the news says, and to say how much is out there. Only when all is quiet."""
    r.until(lambda: same_book(r), "the book that the news tells of", 20)
    book, a = read_book(r)[0], r.audit()
    net = {}
    for (_, what, _), (came, went) in book.items(): net[what] = net.get(what, 0) + came - went
    assert net.pop("coins") == a["held"], (book, a)
    assert {k: n for k, n in net.items() if n} == {s["good"]: s["n"] for s in a["goods"] if s["n"]}, (book, a)
    return f", and the book of {len(book)} rows says how many coins and goods there are"


def price_book(r):
    """The history of prices has to be what the news says."""
    r.until(lambda: same_prices(r), "the prices that the news tells of", 20)
    sales = sum("Sold" in x["fact"] for x in r.ears.news())
    assert sales, "nobody sold anything"
    return f". The price history has all {sales} sales once{book_and_bank(r)}"


def sorted_goods(w): return sorted((s["good"], s["n"]) for s in w["goods"] if s["n"])


def found_waiting(r):
    """How many finds the bank has not confirmed yet. None if nobody says."""
    line = Line(r, "finds.*")
    try:
        line.ask("$JS.API.CONSUMER.INFO.TARAM.bank", {}, "finds")
        x = next((x for _, x in line.heard(5)), {})
        return x["num_pending"] + x["num_ack_pending"] if "num_pending" in x else None
    finally: line.s.close()


def quiet(r, crowd):
    """Waits until nothing is being made and nothing is in the stream. Nobody waits an hour for the kiln, so that is taken back."""
    for p in crowd:
        for x in p.me()["works"]:
            if x["recipe"] == "kiln": p.act("stop", order=x["id"])
    r.until(lambda: all(p.me()["making"] == 0 for p in crowd), "the saw")
    r.until(lambda: not any(r.http(f"/auctions/{g}")[1]["lots"] for g in ("wood", "plank", "stone")), "the end of the auctions", 60)
    # What a bank held when it died comes to the next one only after 10 s, and may be for somebody who is not in the crowd.
    r.until(lambda: found_waiting(r) == 0, "the finds in the stream", 60)
    last = None
    for _ in range(100):
        now = [(p.me()["coins"], sorted_goods(p.me())) for p in crowd]
        if now == last: return
        last = now
        time.sleep(1.5)
    raise AssertionError("it never gets quiet")


def hangs():
    """Nobody dies, but somebody stands still."""
    with Realm("hangs") as r:
        ana = Player(r, "ana")
        took = []
        for who in ("bank", "world", "gate"):
            t = time.time()
            r.kill_son(who, 19)
            took.append(time.time() - t)
            assert "life 1 is over" in r.log(who)
        assert ana.me()["coins"] == 200
        # Without its father nobody lives on, or a new one would find the old one beside it.
        last = r.son("bank")
        r.alive["bank"].kill(), r.alive["bank"].wait()
        r.until(lambda: not pathlib.Path(f"/proc/{last}/cwd").exists(), "the end of the son", 5)
        assert r.http("/me", None, ana.key)[0] in (503, 504)
        r.start("bank")
        assert ana.me()["coins"] == 200
        for who in ("gate", "world", "bank"):
            r.alive[who].terminate()
            assert r.alive[who].wait(10) == 0, who
        return f"one that hangs was replaced after {', '.join(f'{t:.1f}' for t in took)} s, a gate without a bank says so, and all stop when they are asked to"


def answered():
    """What the bank has said yes to is there after its death, however soon that comes."""
    with Realm("answered", "bank") as r:
        for n in range(6):
            who = f"p{n}"
            assert r.ask("bank", {"Join": {"who": who, "claim": "x"}})[0] == 200
            # The son alone, and at once. If the bank answered before its letters are on disk, they would go with it.
            r.kill_son("bank")
            code, w = r.ask("bank", {"Me": {"who": who}})
            assert code == 200, (who, w)
            # A father gives up after 5 deaths in a short time.
            if n == 2: r.kill("bank"), r.start("bank"), r.until(lambda: r.ask("bank", "Audit")[0] == 200, "the bank")
        # Now many at once. They share a flush, so many hear their yes together, and the death comes right after the first of them.
        # This finds a flush that is missing or late. One that is less than a millisecond late is for the power cuts in `bank_tests.blood`.
        yes, rounds = 0, []
        for n in range(8):
            line, asked = Line(r, "in.*"), {}
            # No father gives up here: this counts as five deaths a minute, so a new one comes before.
            if n % 4 == 0: r.kill("bank"), r.start("bank"), r.until(lambda: r.ask("bank", "Audit")[0] == 200, "the bank")
            for k in range(60): asked[f"in.{line.ask('taram.bank', {'Join': {'who': f'q{n}-{k}', 'claim': 'x'}})}"] = f"q{n}-{k}"
            got = []
            while len(got) < 2 + 5 * n: got += line.heard(10)
            lives = r.log("bank").count("bank: open")
            os.kill(r.son("bank"), 9)
            # What was on its way when it died was said, too.
            while more := line.heard(0.3): got += more
            assert all(x["status"] == 200 for _, x in got), got
            r.until(lambda: r.log("bank").count("bank: open") > lives, "the bank")
            line.s.close()
            line, them = Line(r, "in.*"), [asked[to] for to, _ in got]
            for who in them: line.ask("taram.bank", {"Me": {"who": who}})
            there = []
            while len(there) < len(them): there += (some := line.heard(10)) or [("", {"status": "no answer"})]
            line.s.close()
            assert all(x["status"] == 200 for _, x in there), f"{len(them)} heard yes, and only {sum(x['status'] == 200 for _, x in there)} of them are there"
            yes += len(them)
            rounds.append(len(them))
        assert min(rounds) < 60, f"the bank was always done before it died: {rounds}"
        r.audit()
        return f"6 newcomers were there although the bank was killed right after each yes, and so were {yes} of 480 who asked many at a time and had heard theirs when it died"


def late_gifts():
    """The bank is away while somebody gathers. What they picked waits in the stream."""
    with Realm("late_gifts") as r:
        ana = Player(r, "ana")
        ana.act("walk", x=52, y=46)
        time.sleep(1.5)
        r.alive["bank"].kill(), r.alive["bank"].wait()
        for _ in range(3):
            assert ana.act("gather", x=52, y=46, n=2)[0] == 200
            time.sleep(0.6)
        # And the server of the stream dies, too.
        r.alive["nats"].kill(), r.alive["nats"].wait()
        r.start("nats")
        r.start("bank")
        r.until(lambda: ana.goods() == {"wood": 6}, "six pieces of wood")
        r.audit()
        return "three pickings waited for a dead bank and through a crash of NATS, and came in once"


def borders():
    """A walk through many regions, while the world dies on the way."""
    with Realm("borders") as r:
        ana = Player(r, "ana")
        seen, places = set(), []
        ana.act("walk", x=126, y=94)
        for i in range(600):
            here = [(x, y) for x in range(4) for y in range(3) for b in r.http(f"/region/{x}/{y}")[1]["bodies"] if b["name"] == "ana"] if i % 5 == 0 else []
            seen.update(here)
            code, g = r.ask("world", {"Where": {"who": "ana"}})
            assert code == 200, g
            places.append((g["x"], g["y"]))
            if i == 60: r.kill_son("world")
            if places[-1] == (126500, 94500): break
            time.sleep(0.05)
        assert places[-1] == (126500, 94500), places[-3:]
        back = max(a[0] - b[0] for a, b in zip(places, places[1:]))
        # The map is written every 2 seconds, and that is how far back somebody may find themselves: 12 tiles.
        assert len(seen) >= 3 and back < 14_000, (seen, back)
        return f"walked through {len(seen)} regions, and the death of the world threw nobody back further than {max(back, 0) / 1000:.1f} tiles"


def races():
    """Two races with bets, and a derby that dies in the middle of a third."""
    with Realm("races", "bank", "world", "gate", "derby", betting=3) as r:
        ana, bob = Player(r, "ana"), Player(r, "bob")
        topics = r.dir / "mqtt.txt"
        ears = subprocess.Popen(["mosquitto_sub", "-p", str(r.mqtt), "-t", "taram/#", "-v"], stdout=open(topics, "w"))
        subprocess.run(["mosquitto_pub", "-p", str(r.mqtt), "-t", "taram/market/wood", "-r", "-q", "1", "-m", "a lie"], capture_output=True)
        try:
            def slips(): return r.http("/wagers")[1]
            paid = 0
            for _ in range(2):
                r.until(lambda: slips()[-1]["stage"] == "Open", "betting")
                w = slips()[-1]
                assert sum(p["chance"] for p in w["picks"]) == 1000 and len(w["picks"]) == 4, w
                bets = [(p, i, p.act("bet", wager=w["id"], pick=i, stake=s)[0]) for p, i, s in ((ana, 0, 30), (ana, 1, 30), (bob, 2, 30), (bob, 3, 30))]
                assert all(c in (200, 202) for _, _, c in bets), bets
                r.until(lambda: next(x for x in slips() if x["id"] == w["id"])["stage"] == "Paid", "the end of the race", 60)
                done = next(x for x in slips() if x["id"] == w["id"])
                assert done["winner"] in range(4) and ana.act("bet", wager=w["id"], pick=0, stake=1)[0] == 409, done
                paid += 1
            # 120 in the pool, 90 of it lost, and 5% of that for the treasury, rounded down.
            assert ana.me()["coins"] + bob.me()["coins"] == 400 - 2 * 4, (ana.me(), bob.me())
            r.audit()
            r.kill_son("derby")
            r.until(lambda: slips()[-1]["stage"] == "Open", "the next race")
            bob.act("sell", good="wood", n=2, price=3)
            r.rich("bob", wood=5)
            bob.act("sell", good="wood", n=2, price=3), ana.act("buy", good="wood", n=2, price=3)
            for t in ("taram/wager/", "taram/land/", "taram/market/wood {", "taram/bank online"): r.until(lambda: t in topics.read_text(), f"{t} over MQTT")
            # A bar is there when its 10 seconds are over.
            r.until(lambda: "taram/bar/wood" in topics.read_text(), "a bar", 15)
            bar = json.loads(next(x for x in topics.read_text().splitlines() if x.startswith("taram/bar/wood")).split(" ", 1)[1])
            assert (bar["open"], bar["close"], bar["volume"]) == (3, 3, 2) and abs(bar["at"] / 1000 - time.time()) < 30, bar
            said = topics.read_text()
            assert "a lie" not in said, "anybody can publish"
            assert "ana" not in "".join(x for x in said.splitlines() if x.startswith("taram/wager/")), "who bets is nobody's business"
        finally:
            ears.kill(), ears.wait()
        return f"{paid} races over 4 regions, bets paid out, the house took its 5% and nothing else, and prices and odds went out over MQTT"


def void():
    """Nobody reports a result."""
    with Realm("void", "bank", "gate") as r:
        ana = Player(r, "ana")
        now = time.time_ns()
        ask = {"Open": {"id": "duel", "title": "Who falls first", "picks": [{"name": "one", "chance": 500}, {"name": "two", "chance": 500}], "closes": now + 3 * 10**9, "due": now + 6 * 10**9}}
        assert r.ask("bank", ask)[0] == 200 and r.ask("bank", ask)[0] == 200
        assert ana.act("bet", wager="duel", pick=1, stake=50)[0] in (200, 202) and ana.me()["coins"] == 150
        assert r.ask("bank", {"Result": {"id": "duel", "winner": 1}})[0] == 409, "a result before the close"
        r.audit()
        r.alive["bank"].kill(), r.alive["bank"].wait()
        time.sleep(6)
        r.start("bank")
        r.until(lambda: ana.me()["coins"] == 200, "the stake")
        assert r.http("/wagers")[1][-1]["stage"] == "Void" and r.ask("bank", {"Result": {"id": "duel", "winner": 1}})[1]["stage"] == "Void"
        r.audit()
        return "the stake came back although the bank was dead when the time ran out, and a late result changed nothing"


def outsiders():
    """What a stranger can do to a server that everybody may listen to, and what a program does too fast."""
    with Realm("outsiders") as r:
        ana = Player(r, "ana")
        for _ in range(8):
            for who in ("bank", "world"): subprocess.run(["mosquitto_sub", "-p", str(r.mqtt), "-i", f"taram-{who}", "-t", "taram/bank", "-C", "1", "-W", "1"], capture_output=True)
        r.kill("mosquitto")
        time.sleep(8)
        r.start("mosquitto")
        news = lambda: subprocess.run(["mosquitto_sub", "-p", str(r.mqtt), "-t", "taram/#", "-v", "-W", "2"], capture_output=True, text=True).stdout
        # The server has forgotten everything, and hears it again.
        r.until(lambda: all(t in news() for t in ("taram/bank online", "taram/world online", "taram/land/0/0", "taram/land/3/2")), "all the news again")
        for i in range(10):
            assert r.ask("world", {"Put": {"name": "dragon", "kind": "dragon", "x": 5 + 12 * i, "y": 50, "speed": 0}})[0] == 202
            assert r.ask("world", {"Go": {"name": "dragon", "x": 5, "y": 5, "speed": 1}})[0] == 202
            going = r.ask("world", {"Where": {"who": "thing:dragon"}})[1]
            time.sleep(0.25)
            going = r.ask("world", {"Where": {"who": "thing:dragon"}})[1]
            assert going["to_y"] == 5500 and abs(going["x"] - (5500 + 12000 * i)) < 100, (i, going)
        said = [r.http("/act/cancel", {"id": f"c{n}", "good": "wood", "order": "none"}, ana.key)[0] for n in range(60)]
        assert set(said) == {409, 429} and said.count(409) < 40, said
        assert ana.me()["receipts"] == [], "a letter for nothing"
        assert all(r.log(x).count(": open") == 1 for x in ("bank", "world", "gate")), "somebody died"
        return f"nobody died of strangers with their names nor of an MQTT server that was away for 8 s, and one player got {said.count(429)} of 60 quick commands refused"


def budgets():
    """A quest that hears of what players do, and cannot give away more than its budget."""
    with Realm("budgets", "bank", "gate", roles_later=("merchant",)) as r:
        crowd = [Player(r, n) for n in ("ana", "bob", "cid")]
        give = lambda who, id, coins, budget="quests": r.ask("bank", {"Give": {"gift": {"who": who, "id": id, "coins": coins, "goods": [{"good": "wood", "n": 1}], "budget": budget}}})
        assert give("ana", "q", 5)[0] == 404, "a budget out of nothing"
        for _ in range(2): assert r.ask("bank", {"Fund": {"name": "quests", "total": 100}})[1] == {"name": "quests", "granted": 100, "coins": 100}
        assert r.ask("bank", {"Fund": {"name": "greedy", "total": 10**15}})[0] == 409
        assert give("ana", "q", 60)[0] == give("ana", "q", 60)[0] == 200 and give("bob", "q", 60)[0] == 409
        assert crowd[0].goods() == {"wood": 1} and crowd[1].goods() == {} and crowd[0].me()["coins"] == 260
        # The same id works when there is more.
        assert r.ask("bank", {"Fund": {"name": "quests", "total": 150}})[1]["coins"] == 90 and give("bob", "q", 60)[0] == 200
        # Selling to the merchant and buying back costs something.
        ana = crowd[0]
        r.rich("ana", stone=20)
        price = r.http("/market/stone")[1]
        assert price["bids"] and price["asks"], price
        before = ana.me()["coins"]
        said = ana.act("sell", good="stone", n=20, price=1)
        assert said[0] == 200, said
        r.until(lambda: ana.me()["coins"] == before + 20 * price["bids"][0]["price"] + 10, "the price and a present")
        r.until(lambda: r.http("/market/stone")[1]["asks"] and r.http("/market/stone")[1]["asks"][0]["n"] == 20, "a new offer")
        said = ana.act("buy", good="stone", n=20, price=r.http("/market/stone")[1]["asks"][0]["price"])
        assert said[0] == 200, said
        assert ana.me()["coins"] < before + 10, ana.me()
        # A dead merchant leaves its offers, and the next one takes them for its own.
        for _ in range(3): r.kill_son("merchant")
        r.until(lambda: sum(x["state"] == "Working" for x in r.ask("bank", {"Me": {"who": "merchant"}})[1]["receipts"]) == 6, "two offers for each ware")
        assert r.ask("bank", {"Budget": {"name": "merchant"}})[1]["coins"] == 9990
        # Without the stream the bank goes on, and the news waits for a new one.
        line = Line(r, "in.*")
        line.ask("$JS.API.STREAM.DELETE.TARAM_NEWS", {})
        r.until(lambda: line.heard(1), "the end of the stream")
        begin = time.time()
        for i in range(5): assert give("cid", f"late-{i}", 1)[0] == 200
        assert time.time() - begin < 3, "the bank waits for the news"
        def late():
            line.ask("$JS.API.STREAM.INFO.TARAM_NEWS", {})
            return any(x.get("state", {}).get("messages", 0) >= 10 for _, x in line.heard(1))
        r.until(late, "the late news in a new stream", 15)
        r.audit()
        kinds = {k for k, _ in r.ears.facts()}
        assert kinds == {"Joined", "Welcomed", "Rewarded", "Given", "Sold"}, kinds
        return "a budget paid what was in it and no coin more, twice asked was once paid, and buying back from the merchant cost something, and news waited for a stream that was gone"


def contests():
    """A contest of sellers: two friends who sell to each other, a bank that is away when the time is up, and news that is lost."""
    with Realm("contests", "bank", "world", "gate", roles_later=("contests",), rounds=12) as r:
        ana, ben, x, y = (Player(r, n) for n in ("ana", "ben", "xan", "yan"))
        for p in (ana, x, y): r.rich(p.name, 1000, plank=100)
        r.rich("ben", 1000)
        table = lambda key=None: next(t for t in r.http("/contests", key=key)[1] if t["name"] == "sellers")
        def sale(who, to, n):
            price = 3
            assert who.act("sell", good="plank", n=n, price=price)[0] in (200, 202) and to.act("buy", good="plank", n=n, price=price)[0] in (200, 202)
        def begin():
            """Waits for a new round, so that there is time for all of it."""
            r.until(lambda: table()["left"] > 11000 or (table()["over"] and sale(ana, ben, 1)), "a new round")
        begin()
        sale(ana, ben, 5)
        for _ in range(3): sale(x, y, 90), sale(y, x, 90)
        def there():
            mine = {p.name: table(p.key)["you"] for p in (ana, ben, x, y)}
            return mine["ana"]["place"] == 1 and mine["ana"]["n"] >= 5 and mine["ben"]["n"] == -mine["ana"]["n"] and mine["xan"]["n"] == mine["yan"]["n"] == 0
        r.until(there, "the table", 8)
        assert table()["you"] is None and r.http("/contests", key="ana.nonsense")[0] == 401
        # The time is up while the bank is dead. Nobody knows whether it had a sale to tell of, so nobody has won yet.
        ends, coins = table()["ends"], ana.me()["coins"]
        r.alive["bank"].kill(), r.alive["bank"].wait()
        r.until(lambda: table()["over"], "the end of the round", 15)
        time.sleep(1.5)
        assert table()["ends"] == ends and (table()["last"] or {"ended": 0})["ended"] < ends, table()
        r.start("bank"), r.kill_son("contests")
        assert table()["ends"] == ends
        r.until(lambda: r.http("/me", None, ana.key)[0] == 200, "the bank")
        # Anything that happens now shows that all before it was heard.
        Player(r, "zoe")
        r.until(lambda: table()["last"] and table()["last"]["ended"] == ends, "the winners")
        won = table()["last"]
        assert [w["who"] for w in won["winners"]] == ["ana"] and not won["void"], won
        r.until(lambda: ana.me()["coins"] == coins + 100, "the prize")
        story = contest_book(r)
        # One fact is lost while the contests are away. The round is void, and the one after it is a good one again.
        begin()
        sale(ana, ben, 2)
        r.until(lambda: table(ana.key)["you"]["n"] >= 2, "the sale")
        r.alive["contests"].terminate(), r.alive["contests"].wait(10)
        sale(ana, ben, 3)
        line = Line(r, "in.*")
        r.until(lambda: any("Sold" in f and f["Sold"]["n"] == 3 for f in (n["fact"] for n in r.ears.all)), "the news of it")
        line.ask("$JS.API.STREAM.INFO.TARAM_NEWS", {})
        last = line.heard(5)[0][1]["state"]["last_seq"]
        line.ask("$JS.API.STREAM.MSG.DELETE.TARAM_NEWS", {"seq": last})
        assert line.heard(5)[0][1]["success"]
        line.s.close()
        Player(r, "yve")
        r.start("contests")
        r.until(lambda: r.log("contests").count("contests: open") == 3, "the contests")
        coins, ends = ana.me()["coins"], table()["ends"]
        r.until(lambda: table()["over"], "the end of the round", 15)
        Player(r, "una")
        r.until(lambda: table()["last"]["ended"] == ends, "its end")
        assert table()["last"] == {"ended": ends, "void": True, "winners": []} and ana.me()["coins"] == coins, table()
        r.audit()
        return "two friends who sold to each other got nowhere, nobody won before the bank was back to say that this was all, the prize came once, and a round with lost news was void" + story


def places():
    """A game in which planks are made at a sawmill and sold at the market, and nowhere else."""
    with Realm("places", game=HERE / "games" / "valley.json") as r:
        ana, bob = Player(r, "ana"), Player(r, "bob")
        r.rich("ana", wood=10), r.rich("bob", fish=2, wood=1)
        def go(p, x, y):
            assert p.act("walk", x=x, y=y)[0] == 202
            r.until(lambda: r.ask("world", {"Where": {"who": p.name}})[1]["x"] == x * 1000 + 500 and r.ask("world", {"Where": {"who": p.name}})[1]["y"] == y * 1000 + 500, "the end of a walk")
        saw = {"id": "saw-1", "recipe": "saw", "n": 2}
        code, why = r.http("/act/make", saw, ana.key)
        assert code == 409 and "20, 32" in why["why"], (code, why)
        code, why = r.http("/act/sell", {"id": "s", "good": "wood", "n": 1, "price": 5}, bob.key)
        assert code == 409 and "32, 44" in why["why"] and bob.me()["receipts"] == [], (code, why)
        # What the file ties to no place works anywhere.
        assert bob.act("make", recipe="cook")[0] in (200, 202)
        assert [r.http(f"/region/{x}/1")[1]["places"] for x in (0, 1)] == [[{"kind": "sawmill", "x": 20, "y": 32, "reach": 3}], [{"kind": "market", "x": 32, "y": 44, "reach": 5}]]
        go(ana, 20, 30)
        # The same id, which was refused only for the way, and once more after leaving.
        assert ana.sure("/act/make", saw, ana.key)[0] in (200, 202)
        go(ana, 32, 42), go(bob, 34, 44)
        r.until(lambda: ana.goods() == {"wood": 6, "plank": 6}, "the planks")
        said = ana.sure("/act/make", saw, ana.key)
        assert said[0] == 200 and ana.goods() == {"wood": 6, "plank": 6}, (said, ana.goods())
        assert ana.act("sell", good="plank", n=6, price=10)[0] == 202 and bob.act("buy", good="plank", n=2, price=10)[0] == 200
        offer = ana.done[-1][1]["id"]
        # A new life of the world has not forgotten who stands where. Without any world nobody trades here, but everybody can take back.
        time.sleep(2.2)
        r.kill_son("world")
        assert bob.act("buy", good="plank", n=1, price=10)[0] == 200
        last = r.son("world")
        r.kill("world")
        r.until(lambda: not pathlib.Path(f"/proc/{last}/cwd").exists(), "the end of the son", 5)
        said = r.http("/act/buy", {"id": "b9", "good": "plank", "n": 1, "price": 10}, bob.key)
        assert said[0] in (503, 504), said
        assert ana.act("cancel", good="plank", order=offer)[0] == 200 and ana.goods() == {"wood": 6, "plank": 3}, (ana.done[-1], ana.goods())
        # A program is not on the map, and answers for itself.
        assert r.ask("bank", {"Do": {"who": "ana", "command": {"id": "p1", "act": "sell", "good": "plank", "n": 1, "price": 9}}})[0] == 202
        r.audit()
    with Realm("no_places", "bank", "gate") as r:
        ana = Player(r, "ana")
        assert ana.act("buy", good="wood", n=1, price=1)[0] == 202, "a game without places trades without a world"
    return "planks only at a sawmill, trade only at the market, a no says where the next one is and leaves the id free, and a game without places needs no world to trade"


def quests():
    """Quests out of a file, for players who know nothing of a budget."""
    with Realm("quests", "bank", "world", "gate", roles_later=("quests",)) as r:
        ana, bob = Player(r, "ana"), Player(r, "bob")
        task = lambda p, name: next(t for t in p.sure("/quests", None, p.key)[1] if t["name"] == name)
        assert r.http("/quests")[0] == 401 and task(ana, "carpenter")["state"] == "Later"
        ana.act("walk", x=52, y=46)
        r.until(lambda: ana.act("gather", x=52, y=46, n=5)[0] == 200, "wood")
        r.until(lambda: task(ana, "first-wood")["have"] == 5, "half of a quest")
        assert task(bob, "first-wood")["have"] == 0
        # What a program gives is no deed.
        r.rich("bob", wood=50)
        # The end of a quest while the bank is dead is paid by the next bank, and the quests may die meanwhile.
        r.until(lambda: ana.act("gather", x=52, y=46, n=5)[0] == 200, "more wood")
        r.kill_son("bank"), r.kill_son("quests")
        r.until(lambda: ana.me()["coins"] == 220, "the reward")
        assert ana.act("make", recipe="saw", n=2)[0] in (200, 202)
        r.until(lambda: task(ana, "carpenter")["state"] == "Done" and ana.me()["coins"] == 220 - 2 + 30, "the second reward")
        assert ana.act("sell", good="plank", n=6, price=1)[0] == 202 and bob.act("buy", good="plank", n=6, price=1)[0] == 200
        r.until(lambda: task(ana, "trader")["have"] == 6, "a sale")
        # Without the quests everybody plays on, and what they do counts later.
        r.kill("quests")
        r.until(lambda: r.http("/quests", key=bob.key)[0] == 503, "the end of the quests", 10)
        assert bob.act("sell", good="wood", n=20, price=1)[0] == 202 and ana.act("buy", good="wood", n=20, price=1)[0] == 200
        r.start("quests")
        r.until(lambda: bob.goods().get("tonic") == 1 and not task(bob, "trader")["owed"], "a reward for what was done meanwhile")
        # All facts once more, for a consumer that has lost its place.
        r.kill("quests")
        line = Line(r, "in.*")
        line.ask("$JS.API.CONSUMER.DELETE.TARAM_NEWS.quests-quests", {})
        r.until(lambda: any(x.get("success") for _, x in line.heard(1)), "the end of the consumer")
        coins = [p.me()["coins"] for p in (ana, bob)]
        time.sleep(0.5)
        r.start("quests")
        r.until(lambda: r.log("quests").count("quests: open") >= 4, "the quests")
        assert bob.act("sell", good="wood", n=1, price=1)[0] == 202 and ana.act("buy", good="wood", n=1, price=1)[0] == 200
        time.sleep(1.5)
        assert [p.me()["coins"] for p in (ana, bob)] == [coins[0] - 1, coins[1] + 1] and task(ana, "trader")["have"] == 6
        r.audit()
        assert r.ask("bank", {"Budget": {"name": "quests"}})[1]["coins"] == 100000 - 20 - 30 - 25
    poor = WORK / "poor.json"
    book = json.loads(QUESTS.read_text())
    poor.write_text(json.dumps({**book, "budget": 30}))
    richer = WORK / "richer.json"
    richer.write_text(json.dumps({**book, "budget": 100}))
    with Realm("poor", "bank", "gate") as r:
        r.how["quests"][4] = poor
        r.grant(poor)
        r.start("quests")
        ana, bob = Player(r, "ana"), Player(r, "bob")
        r.rich("ana", wood=40), r.rich("bob", wood=40)
        for a, b in ((ana, bob), (bob, ana)): a.act("sell", good="wood", n=20, price=1), b.act("buy", good="wood", n=20, price=1)
        r.until(lambda: sorted(p.me()["coins"] for p in (ana, bob)) == [200, 225] and "has to wait" in r.log("quests"), "one reward of two")
        r.alive["quests"].terminate(), r.alive["quests"].wait(10)
        r.how["quests"][4] = richer
        r.grant(richer)
        r.start("quests")
        r.until(lambda: [p.me()["coins"] for p in (ana, bob)] == [225, 225], "the other reward")
        r.audit()
    return "one quest led to the next, rewards came once through the death of bank and quests and through a second reading of all news, and one that the budget could not pay came when there was more in it"


def prices():
    """What goods have cost, while the program that knows it dies, loses its files, and meets another bank."""
    with Realm("prices", "bank", "gate", roles_later=("prices",)) as r:
        ana, bob = Player(r, "ana"), Player(r, "bob")
        r.rich("ana", 5000, wood=500, plank=500), r.rich("bob", 5000)
        def sale(good, n, price): assert ana.act("sell", good=good, n=n, price=price)[0] == 202 and bob.act("buy", good=good, n=n, price=price)[0] == 200
        assert r.http("/prices/wood/day") == (200, {"good": "wood", "span": "day", "bars": []})
        assert [r.http(p)[0] for p in ("/prices/gold/day", "/prices/wood/week", "/prices/wood")] == [404] * 3
        for price in (5, 9, 2, 4): sale("wood", 10, price)
        r.until(lambda: same_prices(r), "the first prices", 5)
        # Everything that can come in or go out.
        assert ana.act("make", recipe="saw", n=2)[0] == 202
        assert r.ask("bank", {"Charge": {"who": "ana", "id": "toll", "coins": 7, "goods": [{"good": "wood", "n": 3}]}})[0] == 200
        r.until(lambda: ana.me()["making"] == 0, "the saw")
        book_and_bank(r)
        assert {why for _, _, why in read_book(r)[0]} == {"welcome", "reward", "given", "made", "charged"}, read_book(r)
        for days in (0, 32, "x"): assert r.program("book", "-", days).returncode == 2, days
        day = r.http("/prices/wood/day")[1]["bars"][-1]
        assert day["volume"] in (10, 20, 30, 40) and day["close"] == 4, day
        # A sudden death right after a sale, before anything is written, and sales while it is away.
        for price in (3, 6, 8):
            sale("wood", 1, price)
            r.until(lambda: same_prices(r), "a price", 5)
            r.kill_son("prices")
            assert same_prices(r) or r.until(lambda: same_prices(r), "the same prices in another life", 5) is None
        def away():
            r.kill("prices")
            r.until(lambda: r.http("/prices/wood/day")[0] == 503, "the end of the prices", 10)
        away()
        sale("wood", 1, 1), sale("plank", 5, 12)
        r.start("prices")
        r.until(lambda: same_prices(r), "what was sold meanwhile", 10)
        # Without the bookmark it reads everything again, and counts nothing twice.
        time.sleep(1.5)
        away()
        kept = r.dir / "prices"
        assert {p.name for p in kept.glob("*.json")} == {"bookmark.json", "book.json", "good.wood.json", "good.plank.json"}
        (kept / "bookmark.json").unlink()
        r.start("prices")
        sale("plank", 5, 11)
        r.until(lambda: same_prices(r), "the same after a second reading", 10)
        # A folder from before there was a book. It reads the news again for the book, and no bar changes.
        time.sleep(1.5)
        away()
        (kept / "book.json").unlink()
        r.start("prices")
        r.until(lambda: same_prices(r) and same_book(r), "a book out of the old news", 10)
        # Without the stream it goes on with what it has.
        line = Line(r, "in.*")
        line.ask("$JS.API.STREAM.DELETE.TARAM_NEWS", {})
        r.until(lambda: line.heard(1), "the end of the stream")
        sale("plank", 5, 10)
        r.until(lambda: same_prices(r), "prices out of a new stream", 30)
        book_and_bank(r)
        # A book that begins with this stream says that it knows only a part.
        time.sleep(1.5)
        away()
        (kept / "book.json").unlink()
        r.start("prices")
        r.until(lambda: "never came to the book" in read_book(r)[1], "a book that is not complete", 10)
        r.until(lambda: same_prices(r), "the prices with a new book", 5)
        # The same folder is for one program only.
        second = subprocess.run([str(a) for a in r.how["prices"]], capture_output=True, text=True, timeout=20, env=r.env("prices"))
        assert second.returncode == 3 and "another one works" in second.stderr, second
        # A new bank counts from the start. Mixing it with the old one would be wrong, so somebody has to look.
        r.audit()
        r.kill("bank"), r.until(lambda: not pathlib.Path(f"/proc/{r.son('bank')}/cwd").exists(), "the end of the bank", 5)
        shutil.rmtree(r.dir / "vault")
        r.start("bank")
        ana, bob = Player(r, "ana"), Player(r, "bob")
        r.rich("ana", 5000, wood=500)
        sale("wood", 1, 7)
        assert r.alive["prices"].wait(15) == 3 and "A new bank needs a new folder" in r.log("prices"), r.log("prices")
        return "the bars of three spans and the book are those that this script counts from the news, through deaths, a lost bookmark and a lost stream, and the news of another bank is refused"


def payments():
    """Players pay each other, and a hundred false names cannot collect their welcome."""
    with Realm("payments", "bank", "gate") as r:
        ana, bob, boss = Player(r, "ana"), Player(r, "bob"), Player(r, "boss")
        why = lambda said: said[1].get("why") or said[1]["note"]
        said = ana.act("pay", to="bob", coins=1)
        assert said[0] == 409 and "you can give away 0 coins" in why(said) and ana.me()["can_pay"] == 0, said
        r.rich("ana", 50)
        assert ana.me()["can_pay"] == 50
        # A name that nobody has takes nothing, and leaves the id free.
        pay = {"id": "rent", "to": "cid", "coins": 30}
        assert r.http("/act/pay", pay, ana.key)[0] == 404 and r.http("/act/pay", {**pay, "to": "../x"}, ana.key)[0] == 404
        cid = Player(r, "cid")
        for _ in range(3): assert ana.sure("/act/pay", pay, ana.key)[0] == 200
        r.kill_son("bank")
        # The same id after a death, and with another amount: it is the same command.
        assert ana.sure("/act/pay", pay, ana.key)[0] == ana.sure("/act/pay", {**pay, "coins": 5}, ana.key)[0] == 200
        assert (ana.me()["coins"], cid.me()["coins"], cid.me()["got"], cid.me()["can_pay"]) == (220, 230, [{"from": "ana", "coins": 30}], 30)
        assert r.http("/act/pay", pay)[0] == 401
        assert [ana.act("pay", to=t, coins=c)[0] for t, c in (("ana", 1), ("bob", 0), ("bob", 21), ("bob", 2**63))] == [409] * 4
        assert cid.act("pay", to="bob", coins=30)[0] == 200 and bob.me()["got"] == [{"from": "cid", "coins": 30}]
        # Many come under false names, straight to the bank, and try to give their welcome to one.
        line = Line(r, "in.*")
        def each(what):
            n = sum(line.ask("taram.bank", what(f"f{i}")) > 0 for i in range(100))
            out = []
            while len(out) < n:
                got = line.heard(5)
                assert got, len(out)
                out += [x["status"] for _, x in got]
            return set(out)
        do = lambda id, **c: lambda who: {"Do": {"who": who, "command": {"id": id, **c}}}
        assert each(lambda who: {"Join": {"who": who, "claim": "x"}}) == {200}
        assert each(do("a", act="pay", to="boss", coins=1)) == {409}
        assert each(do("b", act="buy", good="tonic", n=1, price=200)) == {202} and each(do("c", act="pay", to="boss", coins=1)) == {409}
        assert each(do("d", act="cancel", good="tonic", order="b")) == {200} and each(do("e", act="pay", to="boss", coins=1)) == {409}
        assert boss.me()["coins"] == 200 and r.ask("bank", {"Me": {"who": "f7"}})[1]["coins"] == 200
        r.audit()
        return "players paid each other once however often they asked, also through a death of the bank, and 100 false names could not give away a coin of their welcome"


class Watch(threading.Thread):
    """Listens to who comes and goes, as a shop would, and keeps only who is where."""
    def __init__(self, realm):
        super().__init__(daemon=True)
        self.line, self.there, self.all, self.over = Line(realm, "taram.seen.*"), {}, [], False
        self.start()

    def run(self):
        while not self.over:
            for subject, x in self.line.heard(0.2):
                s = x["sight"]
                self.all.append(s)
                if s == "Began":
                    self.there = {}
                    continue
                (kind, f), = s.items()
                where = next(iter(f["to"].values()))
                spot = (where["kind"], where["x"], where["y"]) if "x" in where else where["name"]
                assert subject == f"taram.seen.{kind.lower()}"
                now = self.there.setdefault(spot, set())
                now.add(f["who"]) if kind == "Came" else now.discard(f["who"])


def sights():
    """A shop, a dragon and a quest that notice who comes, while the world dies."""
    game = json.loads((HERE / "games" / "valley.json").read_text())
    tour = WORK / "tour.json"
    tour.write_text(json.dumps({"name": "tour", "budget": 1000, "quests": [{"name": "market", "title": "See the market", "deed": "Visit", "place": "market", "coins": 7}, {"name": "dragon", "title": "Meet the dragon", "deed": "Visit", "place": "thing:dragon", "coins": 9, "after": "market"}]}))
    with Realm("sights", game=HERE / "games" / "valley.json", quests_name="tour") as r:
        r.how["quests"][4] = tour
        r.grant(tour)
        r.start("quests")
        w, dice = Watch(r), random.Random(5)
        crowd = [Player(r, f"p{n}") for n in range(8)]
        put = lambda x, y, reach=4: r.ask("world", {"Put": {"name": "dragon", "kind": "dragon", "x": x, "y": y, "speed": 0, "reach": reach}})[0]
        assert put(60, 60, 0) == 202 and r.ask("world", {"Put": {"name": "far", "kind": "eye", "x": 1, "y": 1, "speed": 0, "reach": 257}})[0] == 400
        market = ("market", 32, 44)
        ana = crowd[0]
        ana.act("walk", x=32, y=44)
        r.until(lambda: "p0" in w.there.get(market, ()), "somebody at the market", 10)
        r.until(lambda: ana.me()["coins"] == 207, "the reward for the walk")
        # The dragon comes to her.
        r.until(lambda: put(33, 45) == 202, "a dragon that moves")
        r.until(lambda: "p0" in w.there.get("dragon", ()), "the dragon's prey", 10)
        r.until(lambda: ana.me()["coins"] == 216, "the reward for the dragon")
        near = r.ask("world", {"Near": {"x": 32, "y": 44, "reach": 3}})
        assert near[0] == 200 and {b["name"] for b in near[1]} == {"p0", "thing:dragon"}, near
        assert r.ask("world", {"Remove": {"name": "dragon"}})[0] == 202
        r.until(lambda: not w.there.get("dragon"), "the end of the dragon", 10)
        # Everybody walks about between the places, and the world and the stream are gone now and then.
        spots = [(p["kind"], p["x"], p["y"], p["reach"]) for p in game["places"]]
        line = Line(r, "in.*")
        for i in range(24):
            for p in crowd:
                _, x, y, _ = dice.choice(spots)
                p.act("walk", x=x + dice.randrange(-6, 7), y=y + dice.randrange(-6, 7))
            time.sleep(dice.uniform(0.1, 0.8))
            if i in (6, 12, 18): r.kill_son("world")
        def right():
            at = {p.name: r.ask("world", {"Where": {"who": p.name}})[1] for p in crowd}
            if any((a["x"], a["y"]) != (a["to_x"], a["to_y"]) for a in at.values()): return False
            want = {(k, x, y): {n for n, a in at.items() if (a["x"] - x * 1000 - 500) ** 2 + (a["y"] - y * 1000 - 500) ** 2 <= (reach * 1000) ** 2} for k, x, y, reach in spots}
            return want == {s: w.there.get(s, set()) for s in want}
        r.until(right, "the truth about who is where")
        assert w.all.count("Began") >= 3 and w.is_alive(), w.all.count("Began")
        # Whoever ever came to the market has got the reward, and once.
        came = {s["Came"]["who"] for s in w.all if "Came" in s and "Place" in s["Came"]["to"] and s["Came"]["to"]["Place"]["kind"] == "market"}
        r.until(lambda: all(p.me()["coins"] == 200 + 7 * (p.name in came) + 9 * (p is ana) for p in crowd), "the rewards", 15)
        # Without the stream the world makes a new one and begins again. The quests would make it, too.
        r.kill("quests")
        r.until(lambda: not pathlib.Path(f"/proc/{r.son('quests')}/cwd").exists(), "the end of the quests", 5)
        began = w.all.count("Began")
        line.ask("$JS.API.STREAM.DELETE.TARAM_SEEN", {})
        for p in crowd: p.act("walk", x=32, y=44)
        r.until(lambda: w.all.count("Began") > began and right() and len(w.there[market]) == 8, "a new beginning", 20)
        r.audit()
        w.over = True
        return f"the world told {len(w.all)} times who came and went, through 3 deaths and the loss of its stream, and in the end a listener knew exactly who is where; a dragon took its reach along, and {len(came)} visitors were rewarded once"


def backups():
    """A copy of everything while everybody plays. Later the whole realm goes back to it."""
    def program(*what): return r.program(*what, wait=100)
    with Realm("backups", "bank", "world", "gate", "merchant", roles_later=("quests", "contests", "prices"), rounds=10) as r:
        at, dice, stop = "-", random.Random(3), threading.Event()
        crowd = [Player(r, f"p{n}") for n in range(12)]
        ana = Player(r, "ana")
        for p in crowd: r.rich(p.name, 1000, wood=100, plank=50, stone=50)
        def gifts():
            # One after the other to ana, who does nothing. So her stones say which moment it is.
            n = 0
            while not stop.is_set():
                n += 1
                r.ask("bank", {"Give": {"gift": {"who": "ana", "id": f"stone-{n}", "coins": 0, "goods": [{"good": "stone", "n": 1}]}}})
        with concurrent.futures.ThreadPoolExecutor(len(crowd) + 1) as pool:
            jobs = [pool.submit(idle, r, p, random.Random(dice.random()), stop) for p in crowd] + [pool.submit(gifts)]
            try:
                time.sleep(4)
                kept = program("backup", at, "noon")
                assert kept.returncode == 0 and [l.split()[:2] for l in kept.stdout.splitlines()] == [["prices", "200"], ["contests", "200"], ["quests", "200"], ["bank", "200"]], kept
                again = program("backup", at, "noon")
                assert again.returncode == 1 and again.stdout.count(" 409 ") == 4, again
                refused = program("forget-news", at)
                assert refused.returncode == 1 and "stop the bank first" in refused.stderr, refused
                time.sleep(4)
            finally: stop.set()
            for j in jobs: j.result()
        r.audit()
        quiet(r, crowd)
        late, news = ana.goods()["stone"], r.ears.news()
        ana.new_key()
        r.ears.over = True
        # Back to noon. The servers stay, and so do the map and the secret of the keys.
        for who in ("gate", "merchant", "quests", "contests", "prices", "world", "bank"):
            r.alive[who].terminate()
            assert r.alive[who].wait(10) == 0, who
        assert program("forget-news", at).returncode == 0
        for folder in ("vault", "diaries", "contests", "prices"):
            (r.dir / folder).rename(r.dir / f"{folder}.old")
            shutil.copytree(r.dir / f"{folder}.backups" / "noon", r.dir / folder)
        r.ears = Ears(r)
        for who in ("bank", "world", "quests", "contests", "prices", "gate"): r.start(who)
        for who in ("bank", "world", "quests", "contests", "prices", "gate"): r.until(lambda: r.log(who).count(f"{who}: open") == 2, who)
        r.audit()
        # The bank of noon knows nothing of a key that ended later. So the old one is good again, until somebody ends it again.
        assert r.http("/me", None, ana.key)[0] == 401
        ana.key = ana.ended.pop()
        assert 0 < ana.goods()["stone"] < late, (ana.goods(), late)
        old = ana.key
        ana.new_key()
        assert r.http("/me", None, old)[0] == 401
        # The next number says how far the bank had come, and the old news what was true then.
        Player(r, "zoe")
        r.until(lambda: any("Joined" in x["fact"] and x["fact"]["Joined"]["who"] == "zoe" for x in r.ears.all), "the news of zoe")
        first = min(x["n"] for x in r.ears.all)
        # What the bank had done by then but not yet said is in the copy, too. It says that now, word for word with the same time.
        again = {x["n"]: x for x in r.ears.all}
        want = sum(x["fact"]["Given"]["n"] for x in news if (x["n"] < first or again.get(x["n"]) == x) and "Given" in x["fact"] and x["fact"]["Given"]["who"] == "ana")
        assert first < news[-1]["n"] and ana.goods()["stone"] == want, (first, news[-1]["n"], ana.goods(), want)
        # Life goes on, also for those who read the news.
        def wood(): return next(t["have"] for t in ana.sure("/quests", None, ana.key)[1] if t["name"] == "first-wood")
        before = wood()
        ana.act("walk", x=52, y=46)
        r.until(lambda: ana.act("gather", x=52, y=46, n=3)[0] == 200, "wood")
        r.until(lambda: wood() > before, "a quest that counts on")
        # The history has every sale of before the backup, and the new one.
        volume = lambda: sum(b["volume"] for b in r.http("/prices/tonic/day")[1]["bars"])
        r.rich("ana", tonic=2)
        assert volume() == 0 and ana.act("sell", good="tonic", n=2, price=1)[0] in (200, 202) and Player(r, "yan").act("buy", good="tonic", n=2, price=1)[0] in (200, 202)
        r.until(lambda: volume() == 2, "a price that is counted on")
        r.audit()
        assert r.alive["prices"].poll() is None and r.alive["quests"].poll() is None
        size = json.loads(kept.stdout.splitlines()[3].split(" ", 2)[2])
        return f"a backup of {size['files']} files took the bank {size['ms']} ms while 12 players went on, and later the whole realm went back to it: {news[-1]['n'] - first + 1} facts were forgotten, ana had the {want} stones of that moment, and quests and prices counted on"


ALL = (a_day, works, auctions, accounts, places, sights, budgets, quests, contests, prices, payments, outsiders, strangers, keys, killed, answered, hangs, late_gifts, borders, races, void, backups)

if __name__ == "__main__":
    subprocess.run(["blood", "build", "taram.main", "-o", PROGRAM], cwd=HERE, check=True, stdout=subprocess.DEVNULL)
    failed, chosen = False, [f for f in ALL if len(sys.argv) == 1 or f.__name__ in sys.argv[1:]]
    try:
        with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("AT_ONCE", "3"))) as pool:
            for name, job in {f.__name__: pool.submit(f) for f in chosen}.items():
                try: print(f"ok      {name}: {job.result()}", flush=True)
                except Exception as e:
                    failed = True
                    print(f"FAILED  {name}, line {[f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename == __file__]}: {type(e).__name__}: {e}", flush=True)
    finally:
        if "KEEP" in os.environ: print(WORK)
        else: shutil.rmtree(WORK, ignore_errors=True)
    raise SystemExit(failed)
