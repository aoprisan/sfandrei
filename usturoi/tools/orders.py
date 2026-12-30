#!/usr/bin/env python3
"""Sends orders to a real kitchen over a real NATS server and a real Mosquitto, kills parts of it, and looks at the page's data.

    tools/orders.py

NATS_SERVER names the program if it is not on the PATH. Every check has servers of its own, and they run side by side.
"""
import collections, concurrent.futures, json, os, pathlib, random, re, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request

HERE = pathlib.Path(__file__).resolve().parent.parent
WORK = pathlib.Path(tempfile.mkdtemp(prefix="usturoi-"))
NATS = os.environ.get("NATS_SERVER", "nats-server")
MOSQUITTO = shutil.which("mosquitto") or "/usr/sbin/mosquitto"
PROGRAM = WORK / "usturoi"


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


sys.path.insert(0, str(HERE / "tools"))
import rush


class Kitchen:
    def __init__(self, name, speed, program=PROGRAM):
        self.program = program
        self.dir = WORK / name
        self.dir.mkdir()
        self.env = {**os.environ, "SPEED": str(speed)}
        self.mqtt, self.nats, self.page, self.entrance = port(), port(), port(), port()
        self.alive = {}
        self.start("mosquitto", MOSQUITTO, "-p", self.mqtt)
        self.start("nats", NATS, "-js", "-sd", self.dir / "js", "-a", "127.0.0.1", "-p", self.nats)
        for p in (self.mqtt, self.nats): self.until(lambda: self.open(p), "a server")
        self.stations()
        self.kitchen()
        self.until(lambda: self.rail()["orders"] and all(s["alive"] for s in self.rail()["stations"]), "the kitchen")

    def __enter__(self): return self

    def __exit__(self, *_):
        for p in self.alive.values(): p.kill()
        for p in self.alive.values(): p.wait()

    def start(self, name, *args):
        with open(self.dir / f"{name}.log", "a") as log:
            self.alive[name] = subprocess.Popen([str(a) for a in args], stdout=log, stderr=log, cwd=HERE, env={**self.env, "PORT": str(self.page), "DOOR": str(self.entrance)})

    def stations(self): self.start("stations", self.program, "stations", f"127.0.0.1:{self.mqtt}")

    def kitchen(self): self.start("kitchen", self.program, "kitchen", f"127.0.0.1:{self.mqtt}", f"nats://127.0.0.1:{self.nats}", self.dir / "journal")

    def door(self):
        """The door, or the next one, and waits until its book is written."""
        n = self.log("door").count("door: open") if "door" in self.alive else 0
        self.start("door", self.program, "door", f"nats://127.0.0.1:{self.nats}")
        self.until(lambda: self.log("door").count("door: open") > n, "the door")

    def kill(self, name):
        self.alive[name].kill()
        self.alive[name].wait()

    def log(self, name): return (self.dir / f"{name}.log").read_text()

    @staticmethod
    def open(p):
        try: return socket.create_connection(("127.0.0.1", p), 1).close() is None
        except OSError: return False

    def until(self, good, what, patience=30):
        end = time.time() + patience
        while time.time() < end:
            try:
                if good(): return
            except (OSError, urllib.error.URLError): pass
            time.sleep(0.05)
        ended = "".join(f"{n} has ended: {self.log(n)[-300:]}\n" for n, p in self.alive.items() if p.poll() is not None)
        log = self.log("kitchen")[-1500:] if "kitchen" in self.alive else ""
        raise AssertionError(f"waited in vain for {what}:\n{ended}{log}")

    def rail(self): return json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.page}/api/rail", timeout=2))

    def ticket(self, id): return next((t for t in self.rail()["tickets"] if t["id"] == id), None)

    def order(self, app, *dishes):
        r = subprocess.run([self.program, "order", f"nats://127.0.0.1:{self.nats}", app, *dishes], capture_output=True, text=True, timeout=20)
        assert r.returncode == 0, r.stderr
        return r.stderr.split()[0]

    def answer(self, job, what, key=None):
        """What the page's buttons do. Gives the HTTP status."""
        key = key or (self.dir / "journal" / "page.key").read_text()
        r = urllib.request.Request(f"http://127.0.0.1:{self.page}/api/answer", json.dumps({"job": job, "answer": what}).encode(), {"Authorization": f"Bearer {key}"})
        try: return urllib.request.urlopen(r, timeout=5).status
        except urllib.error.HTTPError as e: return e.code

    def bar(self, id, dish): return next((b for b in (self.ticket(id) or {"bars": []})["bars"] if b["dish"] == dish), {"stage": "", "job": ""})

    def lose(self, *dishes):
        """An order whose first dish is lost, because its station was off."""
        i = self.order("owl", *dishes)
        self.until(lambda: self.bar(i, dishes[0])["stage"] == "cooking", "the first dish")
        self.kill("stations")
        self.until(lambda: self.bar(i, dishes[0])["stage"] == "away", "a station that is gone")
        self.stations()
        self.until(lambda: self.bar(i, dishes[0])["stage"] == "lost", "a lost dish")
        return i

    def raw(self, *texts):
        """Sends anything, as a program that is not ours could."""
        with socket.create_connection(("127.0.0.1", self.nats), 5) as s:
            s.recv(4096)
            for t in texts: s.sendall(b"PUB usturoi.order %d\r\n%s\r\n" % (len(t.encode()), t.encode()))
            s.sendall(b"PING\r\n")
            while b"PONG" not in s.recv(4096): pass

    def jobs(self):
        """What the stations were told, and fails if they were told anything twice."""
        assert "too full" not in self.log("stations"), "a station got more than it holds"
        lines = [x.split(": ", 1)[1] for x in self.log("stations").splitlines() if "/" in x]
        assert not [x for x in lines if x.endswith(" again")] and len(set(lines)) == len(lines), collections.Counter(lines).most_common(3)
        return lines


def on_time():
    with Kitchen("on_time", 120) as k:
        ids = [k.order("owl", "steak", "fries", "salad"), k.order("bat", "pizza", "tiramisu")]
        k.until(lambda: all((k.ticket(i) or {}).get("served") for i in ids), "both orders")
        starts, ends = [], []
        for t in map(k.ticket, ids):
            for b in t["bars"]:
                starts.append(b["began"] - b["start"])
                ends.append(b["ended"] - t["ready"])
            assert t["served"] >= max(b["ended"] for b in t["bars"])
        # A dish takes up to a tenth longer than usual, which nobody can plan. The machine may be busy, too.
        assert max(starts) < 1000 and -1000 < min(ends) and max(ends) < 2000, (starts, ends)
        assert len(k.jobs()) == 5
        return f"5 dishes started at most {max(starts)} ms late, and were done {min(ends)} to {max(ends)} ms after the plan"


def strange():
    with Kitchen("strange", 600) as k:
        good = json.dumps({"id": "owl-twice", "app": "owl", "dishes": ["salad"]})
        k.raw(good, "nonsense", '{"id":"../../x","app":"owl","dishes":["salad"]}', '{"id":"owl-2","app":"owl","dishes":["dragon"]}', good)
        k.until(lambda: k.log("kitchen").count("an order is refused") == 3, "three refusals")
        k.until(lambda: (k.ticket("owl-twice") or {}).get("served"), "the good order")
        time.sleep(3)
        assert k.jobs() == ["owl-twice/1-salad"] and "dragon" not in k.log("kitchen") and len(k.rail()["tickets"]) == 1
        try:
            urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{k.page}/api/rail", headers={"Host": "evil.example"}), timeout=2)
            raise AssertionError("the page answers to any name")
        except urllib.error.HTTPError as e: assert e.code == 421
        return "3 bad orders refused, one that came twice was cooked once, and the page answers to its own name only"


def killed():
    with Kitchen("killed", 120) as k:
        dice = random.Random(7)
        ids = [k.order("owl", "steak", "fries", "salad", "falafel", "hummus") for _ in range(6)]
        for _ in range(7):
            time.sleep(dice.uniform(0.2, 1.1))
            k.kill("kitchen")
            k.kitchen()
        k.until(lambda: len(k.jobs()) == 30, "30 dishes")
        def served(): return {x.split(":")[0] for x in k.log("kitchen").splitlines() if ": served" in x}
        k.until(lambda: served() == set(ids), "six served orders")
        log = k.log("kitchen")
        assert "nobody knows" not in log and "stuck" not in log, log
        return f"killed 7 times, 30 dishes, none twice; {log.count('before the crash')} were in doubt and settled by the station"


def in_doubt():
    """The kitchen dies while it waits for a station's word, in the one moment that matters. Then the station forgets."""
    settled = []
    for forgets in (False, True):
        with Kitchen(f"in_doubt_{forgets}", 60) as k:
            # A frozen station takes no job and says nothing, and its server keeps the job for it.
            i = k.order("owl", "steak", "salad")
            k.until(lambda: k.ticket(i), "the ticket")
            k.alive["stations"].send_signal(19)
            k.until(lambda: k.ticket(i)["bars"][0]["stage"] == "starts", "the start")
            time.sleep(0.15)
            k.kill("kitchen")
            if forgets:
                k.kill("stations")
                k.stations()
            else: k.alive["stations"].send_signal(18)
            time.sleep(0.5)
            k.kitchen()
            if forgets:
                k.until(lambda: (k.ticket(i) or {"bars": [{"stage": ""}]})["bars"][0]["stage"] == "in doubt", "the doubt")
                time.sleep(1.5)
                assert k.jobs() == [] and "nobody knows whether steak" in k.log("kitchen")
                job = k.bar(i, "steak")["job"]
                assert k.answer(job, "Again") == 202
                k.until(lambda: (k.ticket(i) or {}).get("served"), "the order")
                assert k.jobs().count(job) == 1
                settled.append("in doubt when it forgot, until a person said to cook it again")
            else:
                k.until(lambda: any("steak" in x for x in k.jobs()), "the steak")
                k.until(lambda: "steak was" in k.log("kitchen"), "the end of the doubt")
                k.jobs()
                settled.append("settled when the station knew")
    return "a kitchen that died while starting a dish: " + ", ".join(settled)


def no_word():
    """The station is frozen when a dish should start, for longer than the kitchen waits. Nobody dies."""
    with Kitchen("no_word", 120) as k:
        i = k.order("owl", "steak", "salad")
        k.until(lambda: k.ticket(i), "the ticket")
        k.alive["stations"].send_signal(19)
        k.until(lambda: "no word about steak" in k.log("kitchen"), "a kitchen that gives up waiting")
        k.alive["stations"].send_signal(18)
        k.until(lambda: (k.ticket(i) or {}).get("served"), "the order")
        assert sorted(x.split("-")[-1] for x in k.jobs()) == ["salad", "steak"]
        return "the kitchen asked again when the frozen station was back, and each dish was started once"


def dead_station():
    with Kitchen("dead_station", 120) as k:
        i = k.order("owl", "steak", "fries")
        k.until(lambda: k.ticket(i) and k.ticket(i)["bars"][0]["stage"] == "cooking", "the steak")
        k.kill("stations")
        k.until(lambda: not any(s["alive"] for s in k.rail()["stations"]), "the news", 3)
        late = k.ticket(i)["bars"][1]["start"]
        k.stations()
        k.until(lambda: [b["stage"] for b in k.ticket(i)["bars"]] == ["lost", "held"], "a lost steak, and fries that are held")
        k.until(lambda: k.rail()["now"] > late + 1000, "the time of the fries")
        assert len(k.jobs()) == 1, k.jobs()
        return "noticed; the steak counts as lost and is not started again, and the fries are held back"


def cook_again():
    with Kitchen("cook_again", 200) as k:
        i = k.lose("steak", "fries", "salad")
        job = k.bar(i, "steak")["job"]
        # Long enough for the fries to be late, too.
        time.sleep(2.5)
        assert k.answer(job, "Again", "0" * 32) == 401 and k.answer("owl-1/1-steak", "Again") == 409 and k.answer(job, "Burn") == 400
        # Pressed twice, and the kitchen dies right after it.
        assert k.answer(job, "Again") == 202 and k.answer(job, "Again") == 409
        k.until(lambda: k.bar(i, "steak")["tries"] == 2 and k.bar(i, "steak")["stage"] == "cooking", "the second steak")
        k.kill("kitchen")
        k.kitchen()
        k.until(lambda: (k.ticket(i) or {}).get("served"), "the order")
        mode = (k.dir / "journal" / "page.key").stat().st_mode & 0o777
        steaks = [x for x in k.jobs() if "steak" in x]
        assert steaks == [job, job.replace("/1-", "/1.2-")] and k.bar(i, "steak")["tries"] == 2 and mode == 0o600, (steaks, oct(mode))
        ends = [b["ended"] for b in k.ticket(i)["bars"]]
        assert max(ends) - min(ends) < 1000 and min(ends) - k.ticket(i)["ready"] > 2000, (ends, k.ticket(i)["ready"])
        return f"a lost steak was cooked once more, although the button was pressed twice and the kitchen died after it, and the rest was ready within {max(ends) - min(ends)} ms of it"


def restarted():
    """Only the father is started by hand. The kitchen crashes, and later it hangs."""
    with Kitchen("restarted", 60) as k:
        def son(): return int(re.findall(r"kitchen, life \d+, pid (\d+)", k.log("kitchen"))[-1])
        def life(n): k.until(lambda: k.rail()["life"] == n, f"life {n}")
        ids = [k.order("owl", "steak", "fries", "salad") for _ in range(2)]
        k.until(lambda: len(k.jobs()) == 2, "two steaks")
        os.kill(son(), 9)
        life(2)
        os.kill(son(), 19)
        t = time.time()
        k.until(lambda: "life 2 is over" in k.log("kitchen"), "a kitchen that is killed because it hangs")
        t = time.time() - t
        life(3)
        k.until(lambda: all((k.ticket(i) or {}).get("served") for i in ids), "both orders")
        assert len(k.jobs()) == 6 and "hangs" not in k.log("kitchen"), k.log("kitchen")
        last = son()
        # Without its father the kitchen dies, too, or a new one would find the old one beside it.
        k.kill("kitchen")
        k.until(lambda: not k.open(k.page) and not pathlib.Path(f"/proc/{last}/cwd").exists(), "the end of the son", 5)
        k.kitchen()
        life(1)
        k.alive["kitchen"].terminate()
        assert k.alive["kitchen"].wait(10) == 0
        return f"one crash and one hang, found after {t:.1f} s, and 6 dishes in 2 orders, none twice; the kitchen dies with its father"


def one_hangs():
    """One order hangs while everything else works: its journal is a pipe that nobody writes to, so opening it takes for ever."""
    with Kitchen("one_hangs", 200) as k:
        k.kill("kitchen")
        bad = k.dir / "journal" / "owl-bad"
        bad.mkdir()
        for name in ("CURRENT", "LOCK", "MANIFEST-00000003", "strigoi.tail", "wal-00000002.log"): os.mkfifo(bad / name)
        k.kitchen()
        k.until(lambda: "owl-bad hangs" in k.log("kitchen"), "the name of the order that hangs")
        assert k.rail()["life"] == 1
        shutil.rmtree(bad)
        k.until(lambda: k.rail()["life"] == 2, "another life")
        i = k.order("bat", "salad")
        k.until(lambda: (k.ticket(i) or {}).get("served"), "an order after that")
        return "an order that hung was named, and the kitchen was started again although everything else in it worked"


def supper():
    """Three apps at once, one of them far too loud. The door stays fair, and all who were let in get their food."""
    with Kitchen("supper", 600) as k:
        k.door()
        most, stop = [0], threading.Event()
        def look():
            while not stop.wait(.1):
                d = k.rail()["door"]
                if d: most[0] = max(most[0], d["inside"])
        watcher = threading.Thread(target=look)
        watcher.start()
        try: apps = rush.rush(k.entrance, 12, ["fries", "salad"])
        finally: stop.set(); watcher.join()
        ids = [i for inside, _ in apps.values() for i in inside]
        k.until(lambda: k.rail()["door"]["inside"] == 0, "an empty house")
        jobs = k.jobs()
        assert len(jobs) == 2 * len(ids) and {j.split("/")[0] for j in jobs} == set(ids), (len(jobs), len(ids))
        said = {n: s for n, (_, s) in apps.items()}
        assert most[0] <= 16 and said["bat"][503] > 20 and set(said["bat"]) == {202, 503}, (most, said)
        # Each has 3 places of its own. An order stays for 3 or 4 seconds here, so one every 2.5 never needs a fourth.
        assert said["owl"][503] == said["fox"][503] == 0 and min(len(apps[n][0]) for n in ("owl", "fox")) >= 4, said
        return f"bat was turned away {said['bat'][503]} times, owl and fox never; {len(ids)} orders were let in, at most {most[0]} at once, and all were cooked"


def fair():
    """bat fills the grill. owl and fox come last, and get the first burners that are free."""
    with Kitchen("fair", 200) as k:
        k.door()
        for n in range(9): assert rush.knock(k.entrance, {"id": f"bat-{n}", "app": "bat", "dishes": ["steak"]})[0] == 202
        k.until(lambda: len(k.jobs()) == 4, "a full grill")
        for a in ("owl", "fox"): assert rush.knock(k.entrance, {"id": f"{a}-1", "app": a, "dishes": ["steak", "fries"]})[0] == 202
        k.until(lambda: k.bar("owl-1", "steak")["stage"] == k.bar("fox-1", "steak")["stage"] == "queued", "two steaks that wait")
        assert k.bar("owl-1", "fries")["stage"] == "waits", "fries that are not started before their steak"
        k.until(lambda: k.rail()["door"]["inside"] == 0, "an empty house", 40)
        steaks = [j for j in k.jobs() if j.endswith("steak")]
        assert len(steaks) == 11 and {j[:3] for j in steaks[4:6]} == {"owl", "fox"}, steaks
        return "owl and fox came after 9 steaks of bat, and got the next two burners; no station had more than it holds"


def full_stations():
    """A pizza and a steak, while the grill is full and the oven is not. The pizza waits, too."""
    with Kitchen("full_stations", 100) as k:
        for _ in range(4): k.order("bat", "steak")
        k.until(lambda: len(k.jobs()) == 4, "a full grill")
        i = k.order("owl", "steak", "pizza")
        k.until(lambda: k.bar(i, "steak")["stage"] == "queued", "a steak that waits")
        # What the ticket promises at first is what comes true.
        k.until(lambda: k.ticket(i)["served"], "the order", 40)
        t = k.ticket(i)
        gap, off = abs(k.bar(i, "steak")["ended"] - k.bar(i, "pizza")["ended"]), t["served"] - t["ready"]
        # The pizza starts when the steak is known to cook, which takes up to 1.5 s. It needs 0.6 s more, and chance adds up to 0.9 s.
        # A kitchen that does not count the wait for the grill is off by 8 s.
        assert gap < 3500 and -2000 < off < 3500, (gap, off)
        return f"both done within {gap} ms, and {off} ms after the plan that counted the wait"


def door_dies():
    """The house is full. A new door knows that, and an order that comes twice is cooked once."""
    with Kitchen("door_dies", 60) as k:
        k.door()
        def order(app, n): return {"id": f"{app}-{n}", "app": app, "dishes": ["hummus"]}
        # Nothing is served meanwhile.
        k.alive["stations"].send_signal(19)
        try:
            first = [rush.knock(k.entrance, order("bat", n)) for n in range(12)]
            assert [s for s, _ in first] == [202] * 9 + [503] * 3 and all(w >= 1 for _, w in first[9:]), first
            k.kill("door")
            k.until(lambda: not k.open(k.entrance), "the end of the door's son", 5)
            k.door()
            assert "9 in the house" in k.log("door"), k.log("door")
            assert rush.knock(k.entrance, order("bat", 99))[0] == 503
            assert rush.knock(k.entrance, order("bat", 3))[0] == 202, "one that is in already"
            assert rush.knock(k.entrance, order("owl", 1))[0] == 202
            # The door does not need the kitchen.
            k.kill("kitchen")
            assert rush.knock(k.entrance, order("fox", 1))[0] == 202
            son = int(re.findall(r"door, life 1, pid (\d+)", k.log("door"))[-1])
            os.kill(son, 19)
            k.until(lambda: k.log("door").count("door: open") == 3, "another door, because this one hangs")
        finally: k.alive["stations"].send_signal(18)
        k.kitchen()
        k.until(lambda: (k.rail()["door"] or {}).get("inside") == 0, "an empty house", 40)
        assert len(k.jobs()) == 11
        k.alive["door"].terminate()
        assert k.alive["door"].wait(10) == 0
        return "a full house stayed full for two new doors, orders came in without a kitchen, and 11 were cooked once each"


def door_strangers():
    with Kitchen("door_strangers", 600) as k:
        k.door()
        good = {"id": "owl-1", "app": "owl", "dishes": ["salad"]}
        for want, order, headers in (
            (415, good, {"Content-Type": "text/plain"}), (421, good, {"Host": "evil.example"}), (403, {**good, "app": "cat"}, None), (400, {**good, "id": "bat-1"}, None),
            (400, {**good, "id": "owl-../x"}, None), (400, {**good, "dishes": ["cat"]}, None), (400, b"{", None), (400, b"\xff" * 100, None),
        ):
            got = rush.knock(k.entrance, order, headers)[0]
            assert got == want, (got, want, order, headers)
        try: big = rush.knock(k.entrance, b"[" * 5_000_000)[0]
        except OSError: big = 413
        assert big in (400, 413), big
        # A sign that is not from the door.
        with socket.create_connection(("127.0.0.1", k.nats), 5) as s:
            s.recv(4096)
            s.sendall(b"PUB usturoi.door 3\r\n{}}\r\nPING\r\n")
        # Without NATS nobody can come in, and it says so at once.
        k.kill("nats")
        k.until(lambda: rush.knock(k.entrance, good)[0] == 503, "a door that says no")
        k.start("nats", NATS, "-js", "-sd", k.dir / "js", "-a", "127.0.0.1", "-p", k.nats)
        k.until(lambda: rush.knock(k.entrance, good)[0] == 202, "a door that is open again")
        k.until(lambda: len(k.jobs()) == 1 and k.rail()["door"]["inside"] == 0, "the only good order")
        return "9 bad orders refused, a no while NATS was away, and a yes afterwards"


def ready_or_off():
    with Kitchen("ready_or_off", 200) as k:
        i = k.lose("steak", "salad")
        assert k.answer(k.bar(i, "steak")["job"], "Ready") == 202
        k.until(lambda: k.ticket(i)["served"], "the order")
        assert len(k.jobs()) == 2
        o = k.lose("pizza", "salad")
        assert k.answer(k.bar(o, "pizza")["job"], "Off") == 202
        k.until(lambda: k.ticket(o)["off"], "an order that is called off")
        k.kill("kitchen")
        k.kitchen()
        # Longer than the plan, and than NATS waits before it gives an order to somebody else.
        time.sleep(11)
        assert len([x for x in k.jobs() if x.startswith(o)]) <= 1 and k.log("kitchen").count(f"{o}: called off") == 1
        return "one lost dish was good to serve; the other order was called off, stayed off after a crash, and nothing more was cooked for it"


if __name__ == "__main__":
    subprocess.run(["blood", "build", "usturoi.main", "-o", PROGRAM], cwd=HERE, check=True, stdout=subprocess.DEVNULL)
    failed = False
    try:
        with concurrent.futures.ThreadPoolExecutor() as pool:
            for name, job in {f.__name__: pool.submit(f) for f in (on_time, strange, killed, in_doubt, no_word, dead_station, cook_again, restarted, one_hangs, supper, fair, full_stations, door_dies, door_strangers, ready_or_off)}.items():
                try: print(f"ok      {name}: {job.result()}")
                except Exception as e:
                    failed = True
                    print(f"FAILED  {name}: {type(e).__name__}: {e}")
    finally: shutil.rmtree(WORK, ignore_errors=True)
    raise SystemExit(failed)
