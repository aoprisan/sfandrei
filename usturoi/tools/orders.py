#!/usr/bin/env python3
"""Sends orders to a real kitchen over a real NATS server and a real Mosquitto, kills parts of it, and looks at the page's data.

    tools/orders.py

NATS_SERVER names the program if it is not on the PATH. Every check has servers of its own, and they run side by side.
"""
import collections, concurrent.futures, json, os, pathlib, random, shutil, socket, subprocess, tempfile, time, urllib.error, urllib.request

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
                settled.append("in doubt when it forgot")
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
        k.until(lambda: k.ticket(i)["bars"][1]["stage"] == "away", "fries that wait for their station")
        k.stations()
        k.until(lambda: [b["stage"] for b in k.ticket(i)["bars"]] == ["lost", "cooking"], "fries, and a lost steak")
        k.jobs()
        return "noticed; the steak counts as lost and is not started again, and the fries waited for their station"


subprocess.run(["blood", "build", "usturoi.main", "-o", PROGRAM], cwd=HERE, check=True, stdout=subprocess.DEVNULL)
failed = False
try:
    with concurrent.futures.ThreadPoolExecutor() as pool:
        for name, job in {f.__name__: pool.submit(f) for f in (on_time, strange, killed, in_doubt, no_word, dead_station)}.items():
            try: print(f"ok      {name}: {job.result()}")
            except Exception as e:
                failed = True
                print(f"FAILED  {name}: {type(e).__name__}: {e}")
finally: shutil.rmtree(WORK, ignore_errors=True)
raise SystemExit(failed)
