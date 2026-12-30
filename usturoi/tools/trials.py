#!/usr/bin/env python3
"""Runs all five trials against a real Mosquitto and a real NATS server, and fails if one breaks its promise.

    tools/trials.py

NATS_SERVER names the program if it is not on the PATH. Takes about 20 seconds after the build.
"""
import collections, concurrent.futures, http.client, os, pathlib, shutil, signal, socket, subprocess, tempfile, threading, time

HERE = pathlib.Path(__file__).resolve().parent.parent
WORK = pathlib.Path(tempfile.mkdtemp(prefix="usturoi-"))
NATS = os.environ.get("NATS_SERVER", "nats-server")
MOSQUITTO = shutil.which("mosquitto") or "/usr/sbin/mosquitto"
alive = []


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


def start(*args):
    p = subprocess.Popen([str(a) for a in args], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    alive.append(p)
    return p


def server(at, *args):
    """A server whose words nobody reads, once it listens."""
    p = subprocess.Popen([str(a) for a in args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    alive.append(p)
    for _ in range(100):
        try:
            return socket.create_connection(("127.0.0.1", at), 1).close()
        except OSError:
            time.sleep(0.05)
    raise SystemExit(f"{args[0]} does not listen")


def said(p):
    text = p.communicate(timeout=60)[1]
    assert p.returncode == 0, text
    return text


def run(*args):
    return said(start(*args))


def stove(where):
    lines = (where / "stove").read_text().splitlines()
    twice = [k for k, n in collections.Counter(lines).items() if n > 1]
    assert not twice, f"done twice: {twice}"
    return lines


def guess():
    return run(WORK / "guess", HERE / "model").strip().replace("\n", "; ")


def dish_changes():
    """One dish starts later than planned, one order is called off, and one answer comes to a wait that is not open."""
    dish, at = WORK / "dish", WORK / "changes"
    p = start(dish, at, 3, 4000)
    time.sleep(0.8)
    run(dish, "later", at, "order-0", 1, "steak", 3000)
    run(dish, "off", at, "order-1", 2)
    time.sleep(2.2)
    run(dish, "off", at, "order-2", 2)
    out = said(p)
    assert out.count("served") == 2 and "order-2: called off" in out, out
    mine = [x for x in stove(at) if "order-0" in x]
    assert mine == ["fire order-0 fries", "fire order-0 steak", "fire order-0 salad"], mine
    assert [x for x in stove(at) if "order-2" in x] == ["fire order-2 steak", "bin order-2 steak"]
    assert run(dish, at, 3).count("served") == 2 and len(stove(at)) == 8
    return "the steak went behind the fries, one order was undone, and an answer to the wrong wait did not count"


def dish_kill():
    dish, at = WORK / "dish", WORK / "kill"
    p = start(dish, at, 20, 2000)
    # The steaks start 600 ms after the program does.
    while not (at / "stove").exists():
        time.sleep(0.002)
    time.sleep(0.01)
    p.kill()
    p.communicate()
    out = run(dish, at, 20)
    doubts = out.count("InDoubt")
    if doubts:
        run(dish, "look", at)
        out = run(dish, at, 20)
    assert out.count("served") == 20 and len(stove(at)) == 60, out
    return f"20 orders at once, killed: {doubts} dishes in doubt, 60 cooked, none twice"


def orders():
    at = port()
    server(at, NATS, "-js", "-sd", WORK / "js", "-a", "127.0.0.1", "-p", at)
    url, where, orders = f"nats://127.0.0.1:{at}", WORK / "orders-done", WORK / "orders"
    where.mkdir()
    sent = run(orders, "send", url, 60).strip()
    assert "kept 60 and knew 60" in sent, sent
    ann, bob, cyd = (start(orders, "work", url, where, w) for w in ("ann", "bob", "cyd"))
    time.sleep(0.7)
    ann.kill()
    time.sleep(0.3)
    bob.send_signal(signal.SIGSTOP)
    time.sleep(2.6)
    bob.send_signal(signal.SIGCONT)
    ann.communicate()
    told = " ".join(said(p).strip() for p in (bob, cyd))
    assert "left: 0" in run(orders, "left", url)
    lines = stove(where)
    assert len(lines) == len({x.split()[1] for x in lines}) == 60, lines
    return f"{sent}; ann was killed and bob frozen; {told}; 60 cooked, none twice"


def grill():
    at = port()
    server(at, MOSQUITTO, "-p", at)
    host = start(WORK / "grill", "watch", f"127.0.0.1:{at}", 7)
    time.sleep(0.3)
    node = start(WORK / "grill", "cook", f"127.0.0.1:{at}", 6)
    time.sleep(4.4)
    node.kill()
    node.communicate()
    out = said(host)
    for want in ("grill took: order-1", "fryer took: order-1", "fryer is broken", "marked as old, a job for it is refused"):
        assert want in out, out
    return "both took their job, the fryer broke, and the dead station was noticed"


def door(kind):
    """60 customers for 5 seconds. Every fourth has paid."""
    p = start(WORK / "door", kind)
    at = int(p.stderr.readline())
    end, seen, later, lock = time.time() + 5, collections.defaultdict(list), set(), threading.Lock()

    def customer(i):
        mine, c = [], http.client.HTTPConnection("127.0.0.1", at, timeout=10)
        while time.time() < end:
            t = time.time()
            c.request("GET", "/order" if i % 4 == 0 else "/menu")
            r = c.getresponse()
            r.read()
            mine.append((r.status, (time.time() - t) * 1000))
            if r.status == 503:
                later.add(r.getheader("Retry-After"))
                time.sleep(0.05)
        with lock:
            for status, ms in mine:
                seen[status].append(ms)

    crowd = [threading.Thread(target=customer, args=(i,)) for i in range(60)]
    for t in crowd: t.start()
    for t in crowd: t.join()
    c = http.client.HTTPConnection("127.0.0.1", at)
    c.request("GET", "/stop")
    c.getresponse().read()
    out = said(p)
    assert set(seen) == {200, 503} and later == {"2"}, (seen.keys(), later)
    limit = out.split("limit: ")[1].split(",")[0]
    return f"{len(seen[200])} taken, half within {sorted(seen[200])[len(seen[200]) // 2]:.0f} ms; {len(seen[503])} told to come back in 2 s; limit {limit} at the end"


# One after the other: they share a folder. The rest runs side by side.
for name in ("guess", "dish", "orders", "grill", "door"):
    subprocess.run(["blood", "build", f"usturoi.trials.{name}.main", "-o", WORK / name], cwd=HERE, check=True, stdout=subprocess.DEVNULL)
failed = False
try:
    with concurrent.futures.ThreadPoolExecutor() as pool:
        jobs = {f.__name__: pool.submit(f) for f in (guess, dish_changes, dish_kill, orders, grill)}
        for name, job in jobs.items():
            try:
                print(f"ok      {name}: {job.result()}")
            except Exception as e:
                failed = True
                print(f"FAILED  {name}: {type(e).__name__}: {e}")
    # By itself and one kind at a time, or the numbers would mean nothing.
    for kind in ("fixed", "gradient"):
        print(f"ok      door {kind}: {door(kind)}")
finally:
    for p in alive:
        if p.poll() is None:
            p.kill()
    shutil.rmtree(WORK, ignore_errors=True)
raise SystemExit(failed)
