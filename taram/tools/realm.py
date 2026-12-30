#!/usr/bin/env python3
"""Runs the whole realm for real, with a crowd of players, kills parts of it, and counts the money.

    tools/realm.py [NAME...]

NATS_SERVER names the program if it is not on the PATH. Every check has servers of its own, and they run side by side.
"""
import concurrent.futures, getpass, json, os, pathlib, random, re, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request

HERE = pathlib.Path(__file__).resolve().parent.parent
WORK = pathlib.Path(tempfile.mkdtemp(prefix="taram-"))
NATS = os.environ.get("NATS_SERVER", "nats-server")
MOSQUITTO = shutil.which("mosquitto") or "/usr/sbin/mosquitto"
PASSWORD = "only for this test"
PROGRAM = WORK / "taram"
GAME = HERE / "games" / "meadow.json"


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Realm:
    def __init__(self, name, *roles, betting=4):
        self.dir = WORK / name
        self.dir.mkdir()
        self.mqtt, self.nats, self.door = port(), port(), port()
        self.alive = {}
        # Everybody may listen, and only bank and world may speak.
        subprocess.run(["mosquitto_passwd", "-c", "-b", self.dir / "passwords", "taram", PASSWORD], check=True, stderr=subprocess.DEVNULL)
        (self.dir / "mosquitto.conf").write_text(f"listener {self.mqtt} 127.0.0.1\nallow_anonymous true\npassword_file {self.dir / 'passwords'}\nacl_file {HERE / 'tools' / 'mosquitto.acl'}\nuser {getpass.getuser()}\n")
        m, n = f"127.0.0.1:{self.mqtt}", f"nats://127.0.0.1:{self.nats}"
        self.how = {
            "mosquitto": [MOSQUITTO, "-c", self.dir / "mosquitto.conf"],
            "nats": [NATS, "-js", "-sd", self.dir / "js", "-a", "127.0.0.1", "-p", self.nats],
            "bank": [PROGRAM, "bank", m, n, GAME, self.dir / "vault"],
            "world": [PROGRAM, "world", m, n, GAME, self.dir / "map.json"],
            "gate": [PROGRAM, "gate", n, self.door, self.dir / "secret"],
            "derby": [PROGRAM, "derby", n, HERE / "model" / "win.txt", betting],
        }
        self.roles = roles or ("bank", "world", "gate")

    def __enter__(self):
        try:
            self.start("mosquitto"), self.start("nats")
            for p in (self.mqtt, self.nats): self.until(lambda: self.open(p), "a server")
            for r in self.roles: self.start(r)
            for r in self.roles: self.until(lambda: f"{r}: open" in self.log(r), r)
        except BaseException: self.__exit__(); raise
        return self

    def __exit__(self, *_):
        for p in self.alive.values(): p.kill()
        for p in self.alive.values(): p.wait()

    def start(self, name):
        with open(self.dir / f"{name}.log", "a") as log:
            self.alive[name] = subprocess.Popen([str(a) for a in self.how[name]], stdout=log, stderr=log, cwd=HERE, env={**os.environ, "MQTT_USER": "taram", "MQTT_PASSWORD": PASSWORD})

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
        r = subprocess.run([PROGRAM, "ask", f"nats://127.0.0.1:{self.nats}", whom, json.dumps(what)], capture_output=True, text=True, timeout=20)
        assert r.stdout, r.stderr
        return int(r.stderr.split()[0]), json.loads(r.stdout)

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


class Player:
    def __init__(self, realm, name):
        self.realm, self.name, self.count, self.done = realm, name, 0, []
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
            s.sendall(b"PUB taram.found 3\r\n{}}\r\nPUB taram.bank 2\r\n\xff\xff\r\nPING\r\n")
            while b"PONG" not in s.recv(4096): pass
        r.until(lambda: "makes no sense" in r.log("bank"), "a refused gift")
        r.audit()
        assert all(r.log(x).count(": open") == 1 for x in ("bank", "world", "gate")), "somebody died"
        assert (r.dir / "secret").stat().st_mode & 0o777 == 0o600
        # Somebody who comes too often.
        said = [r.http("/join", {"name": f"many-{n}", "claim": "a secret that is long enough"})[0] for n in range(40)]
        assert set(said) == {200, 429} and said.count(200) < 30, said
        return f"no for everybody without a key and for 20 kinds of nonsense, and of 40 newcomers at once {said.count(200)} were let in"


def idle(r, p, dice, stop, pause=0):
    """A player who does anything, for as long as it lasts."""
    while not stop.wait(pause):
        good = dice.choice(["wood", "plank", "stone"])
        match dice.randrange(8):
            case 0: p.act("walk", x=dice.randrange(128), y=dice.randrange(96))
            case 1 | 2: p.act("gather", x=52, y=46, n=dice.randrange(1, 6))
            case 3 | 4: p.act("buy", good=good, n=dice.randrange(1, 20), price=dice.randrange(1, 12))
            case 5: p.act("sell", good=good, n=dice.randrange(1, 20), price=dice.randrange(1, 12))
            case 6: p.act("make", recipe="saw", n=dice.randrange(1, 4))
            case 7:
                open_ones = [w for w in p.sure("/wagers", None, None)[1] if w["stage"] == "Open"]
                if open_ones: p.act("bet", wager=open_ones[-1]["id"], pick=dice.randrange(4), stake=dice.randrange(1, 30))
                orders = [b["id"] for a, b, c, _ in p.done if a in ("buy", "sell")]
                if orders: p.act("cancel", good=good, order=dice.choice(orders))


def killed():
    """A crowd plays while bank, world, gate and derby die again and again. Then everything is counted."""
    with Realm("killed", "bank", "world", "gate", "derby") as r:
        dice = random.Random(int(os.environ.get("SEED", "7")))
        crowd = [Player(r, f"p{n}") for n in range(24)]
        for p in crowd: r.rich(p.name, 1000, wood=100, plank=50, stone=50)
        stop, before = threading.Event(), r.audit()
        with concurrent.futures.ThreadPoolExecutor(len(crowd)) as pool:
            jobs = [pool.submit(idle, r, p, random.Random(dice.random()), stop) for p in crowd]
            # A father gives up after 5 deaths in a short time, which is what he is for.
            dead = ["bank"] * 5 + ["world"] * 4 + ["gate"] * 3 + ["derby"] * 2
            dice.shuffle(dead)
            try:
                for who in dead:
                    time.sleep(dice.uniform(0.3, 2))
                    r.kill_son(who)
                    r.audit()
            finally: stop.set()
            for j in jobs: j.result()
        r.audit()
        # Everything that anybody ever sent, once more. Nothing may happen a second time.
        r.alive["derby"].terminate()
        r.alive["derby"].wait(10)
        quiet(r, crowd)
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
        assert different == 0 and r.audit() == money
        n = sum(len(p.done) for p in crowd)
        kinds = {a for p in crowd for a, _, c, _ in p.done if c < 300}
        assert kinds >= {"walk", "gather", "buy", "sell", "make", "bet"}, kinds
        return f"{len(dead)} deaths ({', '.join(f'{dead.count(x)} {x}' for x in sorted(set(dead)))}), {n} commands of {len(crowd)} players, {again} of them sent again: not a coin and not a plank too many or too few"


def sorted_goods(w): return sorted((s["good"], s["n"]) for s in w["goods"] if s["n"])


def quiet(r, crowd):
    """Waits until nothing is being made and nothing is in the stream."""
    r.until(lambda: all(p.me()["making"] == 0 for p in crowd), "the saw")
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


ALL = (a_day, outsiders, strangers, killed, hangs, late_gifts, borders, races, void)

if __name__ == "__main__":
    subprocess.run(["blood", "build", "taram.main", "-o", PROGRAM], cwd=HERE, check=True, stdout=subprocess.DEVNULL)
    failed, chosen = False, [f for f in ALL if len(sys.argv) == 1 or f.__name__ in sys.argv[1:]]
    try:
        with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("AT_ONCE", "3"))) as pool:
            for name, job in {f.__name__: pool.submit(f) for f in chosen}.items():
                try: print(f"ok      {name}: {job.result()}", flush=True)
                except Exception as e:
                    failed = True
                    print(f"FAILED  {name}: {type(e).__name__}: {e}", flush=True)
    finally:
        if "KEEP" in os.environ: print(WORK)
        else: shutil.rmtree(WORK, ignore_errors=True)
    raise SystemExit(failed)
