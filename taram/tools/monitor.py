"""Sample the local demo without giving the browser a NATS account."""
import collections
import json
import re
import subprocess
import shutil
import socket
import threading
import time
import realm


class Crowd:
    """A stop event with a reversible pause for the pretend players."""
    def __init__(self, directory):
        self.stopped = threading.Event()
        self.switch = directory / "crowd"

    def set(self):
        self.stopped.set()

    def paused(self):
        try:
            return self.switch.read_text() == "pause"
        except FileNotFoundError:
            return False

    def wait(self, delay):
        while not self.stopped.wait(delay):
            if not self.paused():
                return False
        return True


class Counts:
    """How much goes by, never what it says. Only the kind of a message is kept."""
    def __init__(self):
        self.lock, self.all, self.regions = threading.Lock(), collections.Counter(), set()

    def add(self, name):
        with self.lock:
            self.all[name] += 1

    def look(self):
        with self.lock:
            return [dict(good=name, n=n) for name, n in sorted(self.all.items())], len(self.regions)

    def subject(self, name):
        parts = name.split(".")
        if parts[:2] == ["taram", "news"] and len(parts) == 3:
            self.add("news." + parts[2])
        elif parts[0] == "taram" and len(parts) > 1:
            self.add("nats." + parts[1])

    def topic(self, name):
        parts = name.split("/")
        if len(parts) > 2:
            self.add("mqtt." + parts[1])
            if parts[1] == "land":
                with self.lock:
                    self.regions.add(name)

    def status(self, code):
        # 503 is the limiter's no, and also that of a program that is away. 429 is for whoever comes too often.
        self.add("http.busy" if code == 503 else "http.often" if code == 429 else "http.late" if code == 504 else "http.answered")


def hear_nats(game, counts, stopped):
    """Counts messages by subject. A payload is skipped by its length and never read."""
    while not stopped.wait(0.5):
        try:
            with socket.create_connection(("127.0.0.1", game.nats), 5) as s:
                s.settimeout(1)
                login = json.dumps({"verbose": False, "pedantic": False, "headers": True, "user": "script", "pass": realm.PASSWORDS})
                s.sendall(b"CONNECT %s\r\nSUB taram.> 1\r\nPING\r\n" % login.encode())
                rest = b""
                while not stopped.is_set():
                    try:
                        new = s.recv(65536)
                    except TimeoutError:
                        continue
                    if not new:
                        break
                    rest += new
                    while (end := rest.find(b"\r\n")) >= 0:
                        head = rest[:end].split()
                        size = 0
                        if head and head[0] in (b"MSG", b"HMSG"):
                            size = int(head[-1]) + 2
                            if len(rest) < end + 2 + size:
                                break
                            counts.subject(head[1].decode())
                        elif head and head[0] == b"PING":
                            s.sendall(b"PONG\r\n")
                        rest = rest[end + 2 + size:]
        except (OSError, ValueError):
            pass


def hear_mqtt(game, counts):
    """Counts messages by topic, without those that were there before. The realm ends the client with everything else."""
    with (game.dir / "listener.log").open("ab") as log:
        client = subprocess.Popen([shutil.which("mosquitto_sub"), "-p", str(game.mqtt), "-R", "-t", "taram/#", "-F", "%t"],
                                  stdout=subprocess.PIPE, stderr=log, text=True)
    game.alive["listener"] = client
    for line in client.stdout:
        counts.topic(line.strip())


def count_http(game, counts):
    """The pretend players try again when the gate says no, and do not write that down. So count it on the way.
    Gives the way without counting, for the monitor itself."""
    ask = game.http

    def counted(*args, **more):
        code, said = ask(*args, **more)
        counts.status(code)
        return code, said
    game.http = counted
    return ask


def latest_race(http):
    """The newest wager with chances from the model."""
    code, wagers = http("/wagers")
    races = [w for w in wagers if w["id"].startswith("race-")] if code == 200 else []
    if not races:
        return None
    race = max(races, key=lambda w: w["closes"])
    winner = race.get("winner")
    return dict(title=race["title"], stage=race["stage"], picks=[dict(good=p["name"], n=p["chance"]) for p in race["picks"]],
                winner="" if winner is None else race["picks"][winner]["name"])


def observe(game, players, crowd):
    counts = Counts()
    http = count_http(game, counts)
    for work in ((hear_nats, game, counts, crowd.stopped), (hear_mqtt, game, counts)):
        threading.Thread(target=work[0], args=work[1:], daemon=True).start()
    start = time.monotonic()
    events = collections.deque(maxlen=80)
    samples = collections.deque(maxlen=60)
    previous = {}
    seen = collections.Counter()
    audit = None
    next_audit = 0
    prices = []
    race = None
    timings = collections.deque(maxlen=60)

    def change(key, value):
        if previous.get(key) != value:
            events.appendleft(f"{elapsed}s · {key} · {value}")
            previous[key] = value

    while not crowd.stopped.is_set():
        elapsed = int(time.monotonic() - start)
        services = []
        for role in game.roles:
            alive = game.alive[role].poll() is None
            # Only publish the supervisor's life number, never log lines.
            with (game.dir / f"{role}.log").open("rb") as log:
                log.seek(max(0, log.seek(0, 2) - 65536))
                lives = re.findall(rb"father: " + role.encode() + rb", life (\d+), pid", log.read())
            if lives:
                seen[role] = int(lives[-1])
            life = seen[role]
            services.append(dict(name=role, alive=alive, life=life))
            change(role, f"life {life}" if alive else "supervisor stopped")
        count = 0
        for p in players:
            end = len(p.done)
            count += end - seen[p.name]
            for act, _, status, _ in p.done[max(seen[p.name], end - 20):end]:
                events.appendleft(f"{elapsed}s · {p.name} · {act} · HTTP {status}")
            seen[p.name] = end
        paused = crowd.paused()
        change("Crowd", "paused" if paused else "running")
        if elapsed >= next_audit:
            try:
                before = time.monotonic()
                code, result = game.ask("bank", "Audit")
                if code != 200:
                    raise ValueError("audit unavailable")
                audit = dict(coins=result["coins"], supply=result["supply"], goods=result["goods"],
                             ok=result["ok"] and result["coins"] == result["supply"],
                             ms=round((time.monotonic() - before) * 1000))
                timings.append(audit["ms"])
                change("Bank audit", "balanced" if audit["ok"] else "failed")
            except (OSError, ValueError, AssertionError, TimeoutError, subprocess.SubprocessError):
                audit = None
                change("Bank audit", "unavailable")
            try:
                code, history = http("/prices/wood/minute")
                prices = [b["close"] for b in history["bars"][-60:]] if code == 200 else []
            except (OSError, ValueError, KeyError):
                prices = []
            try:
                race = latest_race(http)
            except (OSError, ValueError, KeyError, IndexError):
                race = None
            next_audit = elapsed + 10
        samples.append(count)
        flow, regions = counts.look()
        report = dict(flow=flow, regions=regions, race=race, prices=prices, timings=list(timings), at=int(time.time()), uptime=elapsed, services=services, audit=audit,
                      paused=paused, events=list(events), samples=list(samples))
        temp = game.dir / "monitor.tmp"
        temp.write_text(json.dumps(report))
        temp.replace(game.dir / "monitor.json")
        crowd.stopped.wait(1)
