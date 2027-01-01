#!/usr/bin/env python3
"""A storm: for as many seconds as you say (default 45), things die at random while batteries are called.

    tools/storm.py [SECONDS] [SEED]

It starts sfandrei against a Mosquitto of its own and plays everybody else: the forecast that calls for a
battery, the operator, and batteries that obey every order they hear. The operator speaks MQTT or, through `desk`, NATS, and
in the calm only NATS. Meanwhile it kills, stops and haunts the sons, the father and the servers, and cuts the line between them. It fails if

- a battery is told twice, or without a yes
- a run ends in another way than the operator and the battery said, or never ends once it is calm
- a son outlives its father, or there are two of one kind
- something traps that was not asked to
- the father has more file descriptors or memory than after the warm-up

The seed fixes what the storm decides to do, but not how fast the programs are: the same seed gives a similar
storm, not the same one. Needs openssl, mosquitto, its clients, nats-server (or NATS_SERVER=/path/to/it), and /proc. With BINARY it takes that program and builds
none, PORT is the server's, NATS_PORT that of the
other one, and KEEP is a file for the log.
"""
import getpass, json, os, random, re, shutil, signal, socket, ssl, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECONDS = int(sys.argv[1]) if len(sys.argv) > 1 else 45
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else int(time.time())
PORT = os.environ.get("PORT", "18986")
TESTER = ["-h", "127.0.0.1", "-p", PORT, "-u", "tester", "-P", "tester-secret"]
NATS_PORT = int(os.environ.get("NATS_PORT", int(PORT) + 1000))
SITES = ["b%d" % i for i in range(6)]
APPROVAL, DELIVERY = 12.0, 12.0
# Every round has a journal of its own, and ends with a calm in which all accounts are settled.
ROUNDS = max(1, round(SECONDS / 150))
MARGIN_KIB = 4096
dice = random.Random(SEED)
work = tempfile.mkdtemp(prefix="sfandrei-storm-")
binary = os.path.join(work, "sfandrei")
log_path = os.path.join(work, "log")
started = time.time()
lock = threading.RLock()


class Failed(Exception):
    pass


def tell(text):
    print("%6.1f s  %s" % (time.time() - started, text), flush=True)


class Run:
    def __init__(self, site, slot):
        self.site, self.name = site, "%s-%d" % (site, slot)
        self.kw = dice.randint(5, 99)
        self.answer = dice.choices(["yes", "no", "nothing"], [8, 2, 1])[0]
        # A battery that says nothing leaves a doubt to the operator.
        self.reports = dice.random() < 0.5
        # Some operators say everything twice, and the second time too late.
        self.stutters = dice.random() < 0.5
        self.verdict = None
        self.said_yes = False
        self.orders = 0
        self.stage, self.since = None, time.time()
        self.doubts = 0
        self.ended = None
        self.last = 0.0


runs, current = {}, {}
problems = []


def problem(text):
    with lock:
        problems.append(text)
    tell("WRONG: " + text)


# ---- the server and everybody who talks over it ----

class Broker:
    def __init__(self):
        self.conf = os.path.join(work, "conf")
        with open(self.conf, "w") as f:
            # The sample's accounts, without TLS: that ends at `Line`, which has to see what it cuts.
            f.write("per_listener_settings true\nlistener %s 127.0.0.1\nallow_anonymous false\npassword_file %s\nacl_file %s\nset_tcp_nodelay true\npersistence false\nuser %s\n"
                    % (PORT, os.path.join(work, "passwords"), os.path.join(work, "acl"), getpass.getuser()))
        acl, passwords = os.path.join(work, "acl"), os.path.join(work, "passwords")
        with open(acl, "w") as f:
            f.write(open(os.path.join(HERE, "tools", "mosquitto.acl")).read() + "\nuser tester\ntopic readwrite #\nuser sfandrei\ntopic read andrei/+/haunt\n")
        with open(passwords, "w") as f:
            f.write("sfandrei:sfandrei-secret\ntester:tester-secret\n")
        os.chmod(acl, 0o600)
        os.chmod(passwords, 0o600)
        subprocess.run(["mosquitto_passwd", "-U", passwords], check=True)
        self.up = False
        self.ear = None

    def start(self):
        out = open(os.path.join(work, "broker"), "a")
        self.process = subprocess.Popen(["mosquitto", "-c", self.conf], stdout=out, stderr=out)
        for _ in range(100):
            if subprocess.run(["mosquitto_pub", *TESTER, "-t", "ready", "-m", "1"], stderr=subprocess.DEVNULL).returncode == 0:
                break
            time.sleep(0.05)
        else:
            raise Failed("no server")
        self.listen()
        self.up = True
        # Reports and needs are retained, and a server that starts over has none.
        for site in SITES:
            r = reported.get(site)
            if r:
                say("andrei/%s/battery" % site, r, retain=True)
            if current.get(site):
                say("andrei/%s/need" % site, {"run": current[site].name, "kw": current[site].kw}, retain=True)

    def listen(self):
        self.ear = subprocess.Popen(["mosquitto_sub", *TESTER, "-q", "2", "-v", "-t", "storm",
                                     "-t", "andrei/+/discharge", "-t", "andrei/+/activation", "-t", "andrei/+/reservation"],
                                    stdout=subprocess.PIPE, text=True)
        ready = threading.Event()
        threading.Thread(target=hear, args=(self.ear.stdout, ready), daemon=True).start()
        while not ready.is_set():
            say("storm", "x")
            ready.wait(0.1)

    def kill(self):
        self.up = False
        self.process.kill()
        self.process.wait()
        self.ear.kill()
        self.ear.wait()


class Line:
    """What the sons take for the server: a wire to it that can be cut, above all while an order is on it.
    TLS ends here."""

    def __init__(self):
        self.door = socket.create_server(("127.0.0.1", 0))
        self.proof = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        self.proof.load_cert_chain(os.path.join(work, "cert.pem"), os.path.join(work, "key.pem"))
        self.address = "mqtts://localhost:%d" % self.door.getsockname()[1]
        self.open = set()
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            near, _ = self.door.accept()
            threading.Thread(target=self.greet, args=(near,), daemon=True).start()

    def greet(self, plain):
        near = plain
        try:
            plain.settimeout(5)
            near = self.proof.wrap_socket(plain, server_side=True)
            # With a time limit Python waits outside of its lock, so one thread can read while the other writes.
            near.settimeout(3600)
            far = socket.create_connection(("127.0.0.1", int(PORT)), 2)
            far.settimeout(None)
        except OSError:
            near.close()
            return
        pair = (near, far)
        self.open.add(pair)
        threading.Thread(target=self.carry, args=(near, far, pair, True), daemon=True).start()
        self.carry(far, near, pair, False)

    def carry(self, source, target, pair, out):
        ordered = False
        try:
            while True:
                chunk = source.recv(65536)
                if not chunk:
                    break
                # An order at QoS 2 takes two messages: the order, and the word that releases it (0x62).
                if out and stormy and b"/discharge" in chunk:
                    ordered = True
                if out and stormy and (b'"settled","ask"' in chunk or b'"called off","ask"' in chunk) and dice.random() < 0.15:
                    # Everything is done, and the world has yet to hear of it.
                    count("last words lost")
                    strike("act", signal.SIGKILL)
                    break
                if ordered:
                    release = chunk[:1] == b"\x62"
                    fate = dice.random()
                    if fate < 0.12:
                        count("line cut before the " + ("release" if release else "order"))
                        break
                    if fate < 0.2 and release:
                        target.sendall(chunk)
                        count("line cut after the release")
                        break
                    ordered = not release
                target.sendall(chunk)
        except OSError:
            pass
        self.cut(pair)

    def cut(self, pair):
        self.open.discard(pair)
        for s in pair:
            try:
                # The one of the plain socket, because the other thread still uses the TLS on it.
                socket.socket.shutdown(s, socket.SHUT_RDWR)
            except OSError:
                pass
            s.close()


class Room:
    """The control room: a NATS server with TLS and accounts, and an operator who asks and waits for the answer."""

    def __init__(self):
        subprocess.run([os.path.join(HERE, "tools", "certs.sh"), work], check=True)
        self.ca = os.path.join(work, "ca.pem")
        self.trust = ssl.create_default_context(cafile=self.ca)
        self.env = dict(os.environ, NATS_STORE=os.path.join(work, "book"), NATS_CERT=os.path.join(work, "cert.pem"), NATS_KEY=os.path.join(work, "key.pem"),
                        DESK_PASSWORD="desk-secret", OPERATOR_PASSWORD="operator-secret", VIEWER_PASSWORD="viewer-secret")

    def start(self):
        out = open(os.path.join(work, "nats"), "a")
        self.process = subprocess.Popen([os.environ.get("NATS_SERVER", "nats-server"), "-c", os.path.join(HERE, "tools", "nats.conf"),
                                         "-a", "127.0.0.1", "-p", str(NATS_PORT)], stdout=out, stderr=out, env=self.env)
        # Without a control room the storm would go on and blame the desk for its silence.
        time.sleep(0.2)
        if self.process.poll() is not None:
            raise Failed("the NATS server does not start: " + open(os.path.join(work, "nats")).read()[-300:])

    def put(self, topic, payload):
        threading.Thread(target=self.wait, args=(topic.replace("/", ".") + ".operator", json.dumps(payload).encode()), daemon=True).start()

    def wait(self, subject, body):
        try:
            count("desk: " + self.request(subject, body))
        except (OSError, ValueError) as e:
            count("desk: " + ("no answer" if isinstance(e, OSError) else "no sense"))
            if isinstance(e, ValueError):
                problem("the desk answered %s" % e)

    def request(self, subject, body):
        with socket.create_connection(("127.0.0.1", NATS_PORT), 2) as plain:
            plain.settimeout(2.5)
            # What the server says of itself comes before TLS begins, up to the end of the line and no further.
            while plain.recv(1) not in (b"\n", b""):
                pass
            s = self.trust.wrap_socket(plain, server_hostname="localhost")
            s.sendall(b'CONNECT {"user":"operator","pass":"operator-secret","verbose":false,"headers":true,"no_responders":true}\r\nSUB _INBOX.x.%d 1\r\nPUB %s _INBOX.x.%d %d\r\n%s\r\n'
                      % (id(s), subject.encode(), id(s), len(body), body))
            f = s.makefile("rb")
            while True:
                head = f.readline()
                if not head:
                    raise OSError("closed")
                if head.startswith(b"HMSG"):
                    return "nobody there"
                if head.startswith(b"MSG"):
                    text = f.read(int(head.split()[-1]))
                    answer = json.loads(text)
                    return "ok" if answer["ok"] else "refused, " + answer["why"]
                if head.startswith(b"-ERR"):
                    raise ValueError(head)
                if head.startswith(b"PING"):
                    s.sendall(b"PONG\r\n")


def speak(topic, payload):
    """The operator says something, one way or the other."""
    if not stormy or dice.random() < 0.5:
        room.put(topic, payload)
    else:
        say(topic, payload)


reported = {}


def say(topic, payload, retain=False):
    text = payload if isinstance(payload, str) else json.dumps(payload, separators=(",", ":"))
    args = ["mosquitto_pub", *TESTER, "-q", "1", "-t", topic, "-m", text] + (["-r"] if retain else [])
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    talkers.append((time.time(), p))


talkers = []


def reap():
    for item in talkers[:]:
        if item[1].poll() is not None:
            talkers.remove(item)
        elif time.time() - item[0] > 8:
            item[1].kill()


def hear(stream, ready):
    for line in stream:
        topic, _, payload = line.rstrip("\n").partition(" ")
        if topic == "storm":
            ready.set()
            continue
        try:
            body = json.loads(payload)
        except ValueError:
            problem("unreadable on %s: %s" % (topic, payload))
            continue
        run = runs.get(body.get("run"))
        if run is None:
            continue
        with lock:
            leaf = topic.split("/")[2]
            if leaf == "discharge":
                run.orders += 1
                if run.orders > 1:
                    problem("%s: the battery was told %d times" % (run.name, run.orders))
                if not run.said_yes:
                    problem("%s: the battery was told without a yes" % run.name)
                if body["kw"] != run.kw:
                    problem("%s: ordered %s kW, needed %d" % (run.name, body["kw"], run.kw))
                if run.reports:
                    reported[run.site] = {"run": run.name, "kw": run.kw}
                    say("andrei/%s/battery" % run.site, reported[run.site], retain=True)
            elif leaf == "activation":
                if body["stage"] == "stuck":
                    problem("%s is stuck: %s" % (run.name, body["ask"]))
                if (body["stage"], body.get("since")) != run.stage:
                    run.stage, run.since, run.last = (body["stage"], body.get("since")), time.time(), 0.0
                    if body["stage"] == "in doubt":
                        run.doubts += 1
                        count("doubts, order " + ("heard" if run.orders else "lost"))
                        if run.stutters and run.verdict:
                            count("late verdicts")
                            say("andrei/%s/verdict" % run.site, run.verdict)
                if body["stage"] in ("settled", "called off") and run.ended is None:
                    run.ended = (body["stage"], body["kw"])
                    judge(run)
            elif leaf == "reservation" and body["state"] == "released" and run.orders:
                problem("%s: given back although the battery was told" % run.name)


def judge(run):
    stage, kw = run.ended
    if stage == "called off" and run.orders:
        problem("%s: called off, but the battery was told" % run.name)
    if stage == "settled":
        if not run.said_yes:
            problem("%s: settled without a yes" % run.name)
        if kw not in (0, run.kw) or (kw and not (run.orders and run.reports)):
            problem("%s: settled %d kW, of which the battery knows nothing" % (run.name, kw))


def outside(slot):
    """One turn of everybody outside: the forecast, the operator and the batteries."""
    now = time.time()
    for site in SITES:
        with lock:
            run = current.get(site)
            if run is None or run.ended:
                if not calling:
                    continue
                slot[0] += 1
                run = current[site] = Run(site, 900000000 + slot[0])
                runs[run.name] = run
            stage, since = run.stage or (None, None)
            # Whoever hears nothing says it again after a while, as retained states and people do.
            if now - run.last < (0.7 if stage is None else 3.0):
                continue
            if stage is None:
                say("andrei/%s/need" % site, {"run": run.name, "kw": run.kw}, retain=True)
            elif stage == "asking" and run.answer != "nothing":
                if now - run.since < 0.2:
                    continue
                run.said_yes = run.said_yes or run.answer == "yes"
                speak("andrei/%s/approval" % site, {"run": run.name, "yes": run.answer == "yes"})
                # The moment that matters most: kill it while the order is on its way.
                if run.answer == "yes" and stormy and dice.random() < 0.35:
                    strike_soon()
            elif stage == "in doubt" and not (run.reports and run.orders):
                # The battery will not say, or has nothing to say. The operator walks over and looks. Two seconds are enough for any order that is on its way.
                if now - run.since < 2.0 or not broker.up or now - broker_since[0] < 2.0:
                    continue
                verdict = {"run": run.name, "since": since, "happened": run.orders > 0}
                speak("andrei/%s/verdict" % site, verdict)
                run.verdict = verdict
                # The order goes out again, and may be in doubt again.
                if not verdict["happened"] and stormy and dice.random() < 0.6:
                    strike_soon()
            else:
                continue
            run.last = now

# ---- sfandrei ----

def processes():
    """The father's and the sons' processes that are alive: (pid, parent, role)."""
    found = []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            args = open("/proc/%s/cmdline" % pid, "rb").read().split(b"\0")
            state, parent = open("/proc/%s/stat" % pid).read().rpartition(")")[2].split()[:2]
        except OSError:
            continue
        if args[0].decode(errors="replace") == binary and state not in "ZX":
            role = args[1].decode()
            found.append((int(pid), int(parent), role if role in ("watch", "act", "desk") else "father"))
    return found


def strike(role, sig):
    for pid, _, r in processes():
        if r == role:
            try:
                os.kill(pid, sig)
                count("%s %s" % (sig.name, role))
            except OSError:
                pass


def strike_soon():
    threading.Timer(dice.uniform(0, 0.08), strike, args=("act", dice.choice([signal.SIGKILL, signal.SIGSTOP]))).start()


counts = {}


def count(what):
    with lock:
        counts[what] = counts.get(what, 0) + 1


class Father:
    def start(self):
        env = dict(os.environ, HOUR="12", LIMIT_KW="100000", WINDOW_MS="400", PATIENCE_MS="2500", SILENCE_MS="1500",
                   APPROVAL_MS=str(int(APPROVAL * 1000)), DELIVERY_MS=str(int(DELIVERY * 1000)),
                   NATS_URL="tls://desk:desk-secret@localhost:%d" % NATS_PORT, NATS_CA=room.ca,
                   MQTT_USER="sfandrei", MQTT_PASSWORD="sfandrei-secret", MQTT_CA=room.ca)
        env.pop("HAUNTED", None)
        # Then `act` hangs after every order, so all of them end up in doubt.
        self.haunted = stormy and dice.random() < 0.4
        if self.haunted:
            env["HAUNTED"] = "1"
        self.process = subprocess.Popen([binary, line.address, os.path.join(work, "journal-%d" % round_number)] + SITES,
                                        cwd=HERE, env=env, stderr=open(log_path, "a"), stdin=subprocess.DEVNULL)
        self.born, self.first = time.time(), None
        count("fathers")

    def gone(self):
        """Waits until no son is left. None may outlive its father."""
        end = time.time() + 3
        while processes():
            if time.time() > end:
                raise Failed("a son outlived its father: %s" % processes())
            time.sleep(0.02)

    def look(self):
        code = self.process.poll()
        if code is not None:
            if code != 1:
                raise Failed("the father left with %d" % code)
            # Too many deaths. Something outside has to start it again, and that is us.
            count("exiles")
            self.gone()
            self.start()
            return
        sons = [r for _, parent, r in processes() if parent == self.process.pid]
        if len(sons) != len(set(sons)):
            # A son that is being replaced can be seen twice for a moment.
            time.sleep(0.2)
            sons = [r for _, parent, r in processes() if parent == self.process.pid]
            if len(sons) != len(set(sons)):
                raise Failed("two sons of one kind: %s" % sons)
        if time.time() - self.born > 10:
            size = self.size()
            if size is None:
                return
            if self.first is None:
                self.first = size
            elif size[0] > self.first[0] + MARGIN_KIB or size[1] > self.first[1] + 12:
                raise Failed("the father grew from %s to %s (KiB, descriptors)" % (self.first, size))

    def size(self):
        try:
            status = open("/proc/%d/status" % self.process.pid).read()
            return int(re.search(r"VmRSS:\s+(\d+)", status).group(1)), len(os.listdir("/proc/%d/fd" % self.process.pid))
        except (OSError, AttributeError):
            return None


def strike_at_random():
    what = dice.choices(["act", "watch", "desk", "room dies", "room hangs", "haunt", "cut", "server dies", "server hangs", "father dies", "father leaves"], [5, 3, 3, 2, 2, 4, 4, 2, 2, 1, 1])[0]
    if what in ("act", "watch", "desk"):
        strike(what, dice.choice([signal.SIGKILL, signal.SIGSTOP]))
    elif what == "room dies":
        count(what)
        room.process.kill()
        room.process.wait()
        time.sleep(dice.uniform(0, 1.5))
        room.start()
    elif what == "room hangs":
        count(what)
        room.process.send_signal(signal.SIGSTOP)
        time.sleep(dice.uniform(0.2, 2.5))
        room.process.send_signal(signal.SIGCONT)
    elif what == "haunt":
        if father.haunted:
            how = dice.choice(["crash", "trap", "hang", "stall"])
            count("haunt " + how)
            say("andrei/%s/haunt" % dice.choice(SITES), how)
    elif what == "cut":
        count("line cut")
        for pair in list(line.open):
            if dice.random() < 0.6:
                line.cut(pair)
    elif what == "server dies":
        count(what)
        broker.kill()
        time.sleep(dice.uniform(0, 1.5))
        broker.start()
        broker_since[0] = time.time()
    elif what == "server hangs":
        count(what)
        broker.up = False
        broker.process.send_signal(signal.SIGSTOP)
        time.sleep(dice.uniform(0.2, 2.5))
        broker.process.send_signal(signal.SIGCONT)
        broker.up, broker_since[0] = True, time.time()
    elif what == "father dies":
        count(what)
        father.process.kill()
        father.process.wait()
        father.gone()
        father.start()
    else:
        leave()
        father.start()


def leave():
    count("father leaves")
    if father.process.poll() is None:
        father.process.terminate()
    try:
        # 5 s of mercy for each son, and some to spare.
        code = father.process.wait(15)
    except subprocess.TimeoutExpired:
        raise Failed("the father does not leave")
    # 1 if a son had died too often just before.
    if code not in (0, 1):
        raise Failed("the father left with %d" % code)
    father.gone()


def storm(slot):
    global calling, stormy
    calling = stormy = True
    begun = time.time()
    father.start()
    strike_next = time.time() + 3
    while time.time() - begun < SECONDS / ROUNDS:
        outside(slot)
        father.look()
        reap()
        if time.time() > strike_next:
            strike_at_random()
            strike_next = time.time() + dice.expovariate(1 / 2.5)
        if problems:
            raise Failed(problems[0])
        time.sleep(0.02)
    # The calm after it: everything that was begun has to end.
    calling = stormy = False
    leave()
    father.start()
    end = time.time() + APPROVAL + DELIVERY + 30
    while [r for r in runs.values() if not r.ended]:
        outside(slot)
        father.look()
        reap()
        if problems:
            raise Failed(problems[0])
        if time.time() > end:
            raise Failed("never ended: " + ", ".join("%s (%s)" % (r.name, r.stage) for r in runs.values() if not r.ended))
        time.sleep(0.02)
    time.sleep(1)
    leave()
    if father.process.returncode != 0:
        raise Failed("the father left with %d although it was calm" % father.process.returncode)
    traps = [line for line in open(log_path) if "blood trap" in line]
    strange = [line for line in traps if "sfandrei.run_site at plant.blood" not in line]
    if strange or len(traps) > counts.get("haunt trap", 0):
        raise Failed("a trap that nobody asked for: %s" % (strange or traps)[0])
    if problems:
        raise Failed(problems[0])
    summary()


def summary():
    ended = [r.ended[0] for r in runs.values() if r.ended]
    tell("%d runs: %d settled, %d called off. %d orders, %d doubts" % (
        len(runs), ended.count("settled"), ended.count("called off"), sum(r.orders for r in runs.values()), sum(r.doubts for r in runs.values())))


calling = stormy = False
round_number = 0
broker_since = [0.0]
broker, room, line, father = Broker(), Room(), Line(), Father()
code = 1
tell("seed %d, %d s" % (SEED, SECONDS))
try:
    if os.environ.get("BINARY"):
        shutil.copy(os.environ["BINARY"], binary)
    else:
        subprocess.run(["blood", "build", "sfandrei.main", "-o", binary], cwd=HERE, check=True, stdout=subprocess.DEVNULL)
    broker.start()
    room.start()
    slot = [0]
    for round_number in range(1, ROUNDS + 1):
        storm(slot)
    if SECONDS >= 30 and not all(sum(getattr(r, what) for r in runs.values()) for what in ("orders", "doubts")) or SECONDS >= 30 and not counts.get("desk: ok"):
        raise Failed("the storm was too weak to prove anything")
    tell("; ".join("%s: %d" % kv for kv in sorted(counts.items())))
    tell("ok: no battery was told twice")
    code = 0
except (Failed, subprocess.CalledProcessError) as why:
    summary()
    tell("; ".join("%s: %d" % kv for kv in sorted(counts.items())))
    print("storm: FAILED with seed %d: %s" % (SEED, why), file=sys.stderr)
    if os.path.exists(log_path):
        name = str(why).split(":")[0]
        lines = open(log_path).read().splitlines()
        about = [line for line in lines if re.match(r"b\d-\d+$", name) and name in line]
        print("\n".join(about[-20:] + ["..."] + lines[-30:]), file=sys.stderr)
finally:
    stormy = False
    for p in [father, broker, room]:
        if getattr(p, "process", None) and p.process.poll() is None:
            p.process.kill()
    if broker.ear:
        broker.ear.kill()
    for _, p in talkers:
        if p.poll() is None:
            p.kill()
    if os.environ.get("KEEP") and os.path.exists(log_path):
        shutil.copy(log_path, os.environ["KEEP"])
    shutil.rmtree(work, ignore_errors=True)
sys.exit(code)
