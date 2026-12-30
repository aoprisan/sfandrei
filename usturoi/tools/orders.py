#!/usr/bin/env python3
"""Sends orders to a real kitchen over a real NATS server and a real Mosquitto, kills parts of it, and looks at the page's data.

    tools/orders.py

NATS_SERVER names the program if it is not on the PATH. Every check has servers of its own, and they run side by side.
"""
import collections, concurrent.futures, json, os, pathlib, random, re, shutil, socket, subprocess, tempfile, time, urllib.error, urllib.request

HERE = pathlib.Path(__file__).resolve().parent.parent
WORK = pathlib.Path(tempfile.mkdtemp(prefix="usturoi-"))
NATS = os.environ.get("NATS_SERVER", "nats-server")
MOSQUITTO = shutil.which("mosquitto") or "/usr/sbin/mosquitto"
PROGRAM = WORK / "usturoi"


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Kitchen:
    def __init__(self, name, speed):
        self.dir = WORK / name
        self.dir.mkdir()
        self.env = {**os.environ, "SPEED": str(speed)}
        self.mqtt, self.nats, self.page = port(), port(), port()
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
            self.alive[name] = subprocess.Popen([str(a) for a in args], stdout=log, stderr=log, cwd=HERE, env={**self.env, "PORT": str(self.page)})

    def stations(self): self.start("stations", PROGRAM, "stations", f"127.0.0.1:{self.mqtt}")

    def kitchen(self): self.start("kitchen", PROGRAM, "kitchen", f"127.0.0.1:{self.mqtt}", f"nats://127.0.0.1:{self.nats}", self.dir / "journal")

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
        raise AssertionError(f"waited in vain for {what}:\n{self.log('kitchen')[-1500:]}")

    def rail(self): return json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.page}/api/rail", timeout=2))

    def ticket(self, id): return next((t for t in self.rail()["tickets"] if t["id"] == id), None)

    def order(self, app, *dishes):
        r = subprocess.run([PROGRAM, "order", f"nats://127.0.0.1:{self.nats}", app, *dishes], capture_output=True, text=True, timeout=20)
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


subprocess.run(["blood", "build", "usturoi.main", "-o", PROGRAM], cwd=HERE, check=True, stdout=subprocess.DEVNULL)
failed = False
try:
    with concurrent.futures.ThreadPoolExecutor() as pool:
        for name, job in {f.__name__: pool.submit(f) for f in (on_time, strange, killed, in_doubt, no_word, dead_station, cook_again, restarted, one_hangs, ready_or_off)}.items():
            try: print(f"ok      {name}: {job.result()}")
            except Exception as e:
                failed = True
                print(f"FAILED  {name}: {type(e).__name__}: {e}")
finally: shutil.rmtree(WORK, ignore_errors=True)
raise SystemExit(failed)
