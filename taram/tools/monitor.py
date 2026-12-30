"""Sample the local demo without giving the browser a NATS account."""
import collections
import json
import re
import subprocess
import threading
import time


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


def observe(game, players, crowd):
    start = time.monotonic()
    events = collections.deque(maxlen=80)
    samples = collections.deque(maxlen=60)
    previous = {}
    seen = collections.Counter()
    audit = None
    next_audit = 0
    prices = []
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
                code, history = game.http("/prices/wood/minute")
                prices = [b["close"] for b in history["bars"][-60:]] if code == 200 else []
            except (OSError, ValueError, KeyError):
                prices = []
            next_audit = elapsed + 10
        samples.append(count)
        report = dict(prices=prices, timings=list(timings), at=int(time.time()), uptime=elapsed, services=services, audit=audit,
                      paused=paused, events=list(events), samples=list(samples))
        temp = game.dir / "monitor.tmp"
        temp.write_text(json.dumps(report))
        temp.replace(game.dir / "monitor.json")
        crowd.stopped.wait(1)
