#!/usr/bin/env python3
"""How much one bank can take: many players at once, straight to the bank, without gate and world.

    tools/load.py [SECONDS [PLAYERS]]
    tools/load.py long [COMMANDS [PLAYERS]]

It speaks NATS itself, so that no process has to start for a question. The long run (200,000 commands if you name no number, some 14 minutes) looks at the
bank's folder: it fails if that ever has 200 MB, or if the bank dies or does not add up, also after it is killed at the end. Every number is of this machine and its disk.
"""
import itertools, os, random, shutil, statistics, subprocess, sys, time
import realm

GOODS = ("wood", "plank", "stone")


def all_of(line, asks, at_once=32):
    """Asks all of it, and gives the seconds that each took, and the answers."""
    sent, took, said = {}, [], []
    asks = iter(asks)
    more = True
    while more or sent:
        while more and len(sent) < at_once:
            a = next(asks, None)
            if a is None: more = False
            else: sent[line.ask("taram.bank", a)] = time.perf_counter()
        for subject, r in line.heard(10) if sent else ():
            took.append(time.perf_counter() - sent.pop(int(subject.split(".")[1])))
            said.append(r["status"])
    return took, said


def crowd(players, dice, end, tag):
    """What players write: offers that meet each other, things to make, and offers taken back."""
    n, orders = 0, {}
    while time.time() < end:
        n += 1
        who, id = f"p{dice.randrange(players)}", f"{tag}-{n}"
        kind = dice.random()
        c = {"id": id, "good": dice.choice(GOODS)}
        if kind < 0.7: c |= {"act": dice.choice(("buy", "sell")), "n": dice.randrange(1, 5), "price": dice.randrange(4, 8)}; orders[who] = (id, c["good"])
        elif kind < 0.85: c |= {"act": "make", "recipe": "saw", "n": 1}
        elif who in orders: c |= {"act": "cancel", "order": orders[who][0], "good": orders.pop(who)[1]}
        else: continue
        yield {"Do": {"who": who, "command": c}}


def ms(all, part): return 1000 * statistics.quantiles(all, n=100)[part - 1]


def megabytes(folder):
    """Files come and go while the bank works."""
    n = 0
    for p in folder.rglob("*"):
        try: n += p.stat().st_size if p.is_file() else 0
        except FileNotFoundError: pass
    return n / 1e6


def long(commands, players):
    with realm.Realm("long", "bank") as r:
        line, dice, vault = realm.Line(r, "in.*"), random.Random(7), r.dir / "vault"
        names = [f"p{n}" for n in range(players)]
        all_of(line, ({"Join": {"who": w, "claim": "x"}} for w in names))
        # So that nobody runs dry before the end.
        gifts = ({"Give": {"gift": {"who": w, "id": f"start-{k}", "coins": 5000, "goods": [{"good": g, "n": 2000} for g in GOODS]}}} for w in names for k in range(2))
        _, said = all_of(line, gifts)
        assert set(said) == {200}, set(said)
        done, most, begin = 0, 0, time.perf_counter()
        while done < commands:
            part = min(commands - done, commands // 10 or 1)
            took, said, since = [], [], time.perf_counter()
            while len(took) < part:
                t, s = all_of(line, itertools.islice(crowd(players, dice, float("inf"), f"l{done + len(took)}"), min(500, part - len(took))))
                took += t; said += s
                most = max(most, megabytes(vault))
            done += len(took)
            kinds = {s: said.count(s) for s in sorted(set(said))}
            assert not any(s >= 500 for s in kinds), kinds
            print(f"{done:7} commands: {part / (time.perf_counter() - since):4.0f} a second, half within {ms(took, 50):4.0f} ms, 99% within {ms(took, 99):4.0f} ms, all within {1000 * max(took):4.0f} ms, {megabytes(vault):5.0f} MB, {kinds}", flush=True)
        r.audit()
        assert r.log("bank").count(": open") == 1, "the bank died"
        r.kill_son("bank")
        since = time.perf_counter()
        r.audit()
        assert r.log("bank").count(": open") == 2, "that was not a new life"
        print(f"after a kill it adds up again within {time.perf_counter() - since:.1f} s. Its folder never had more than {most:.0f} MB, looked at every 500 commands")
        assert most < 200, "the bank's folder is too large"


def main(seconds, players):
    f = os.open(realm.WORK / "sync", os.O_CREAT | os.O_WRONLY)
    start = time.perf_counter()
    for _ in range(200): os.write(f, b"x" * 512); os.fsync(f)
    print(f"{os.cpu_count()} cores; one fsync takes {(time.perf_counter() - start) * 5:.2f} ms; {players} players")
    with realm.Realm("load", "bank") as r:
        line, dice = realm.Line(r, "in.*"), random.Random(7)
        # Before the players get what there is.
        r.grant(realm.QUESTS)
        names = [f"p{n}" for n in range(players)]
        all_of(line, ({"Join": {"who": w, "claim": "x"}} for w in names))
        _, said = all_of(line, ({"Give": {"gift": {"who": w, "id": "start", "coins": 5000 if players <= 1000 else 0, "goods": [{"good": g, "n": 500} for g in GOODS]}}} for w in names))
        assert set(said) == {200}, set(said)
        vault = r.dir / "vault"
        for at_once in (1, 8, 32):
            size = sum(p.stat().st_size for p in vault.rglob("*") if p.is_file())
            begin = time.perf_counter()
            took, said = all_of(line, crowd(players, dice, time.time() + seconds, f"r{at_once}"), at_once)
            spent = time.perf_counter() - begin
            grew = sum(p.stat().st_size for p in vault.rglob("*") if p.is_file()) - size
            kinds = {s: said.count(s) for s in sorted(set(said))}
            assert not any(s >= 500 for s in kinds), kinds
            print(f"{at_once:3} at once: {len(took) / spent:6.0f} commands a second, half within {ms(took, 50):5.1f} ms, 99% within {ms(took, 99):5.1f} ms, {grew / len(took) / 1000:5.1f} KB each, {kinds}")
        took, _ = all_of(line, ({"Me": {"who": random.choice(names)}} for _ in range(5000)))
        print(f" only looking: half within {ms(took, 50):.1f} ms with 32 at once")
        for bets in (1, 6):
            begin = time.time_ns()
            line.ask("taram.bank", {"Open": {"id": f"full-{bets}", "title": "A full wager", "picks": [{"name": "one"}, {"name": "two"}], "closes": begin + 14 * 10**9, "due": begin + 600 * 10**9}})
            line.heard(5)
            took, said = all_of(line, ({"Do": {"who": f"p{n % players}", "command": {"id": f"w{bets}-{n}", "act": "bet", "wager": f"full-{bets}", "pick": n % 2, "stake": 1}}} for n in range(500 * bets)))
            time.sleep(max(0, 14.2 - (time.time_ns() - begin) / 10**9))
            took, _ = all_of(line, [{"Result": {"id": f"full-{bets}", "winner": 0}}])
            print(f" paying out a wager with {said.count(202)} bets takes {took[0]:.2f} s, and nobody else is served meanwhile")
        # All that was made and sold is still in the stream, so the quests have to catch up.
        def left():
            line.ask("$JS.API.CONSUMER.INFO.TARAM_NEWS.quests-quests", {})
            x = next((x for _, x in line.heard(5)), {})
            return x["num_pending"] + x["num_ack_pending"] if "num_pending" in x else None
        r.start("quests")
        r.until(lambda: "quests: open" in r.log("quests") and left(), "the quests")
        begin, first = time.perf_counter(), left()
        while (last := left()) and time.perf_counter() - begin < seconds: time.sleep(0.02)
        print(f" the quests read {(first - last) / (time.perf_counter() - begin):.0f} facts a second, with {last} of them left")
        r.alive["quests"].terminate(), r.alive["quests"].wait(10)
        def unread():
            line.ask("$JS.API.CONSUMER.LIST.TARAM_NEWS", {})
            x = next((x for _, x in line.heard(5)), {})
            return next((c["num_pending"] + c["num_ack_pending"] for c in x.get("consumers") or [] if c["name"].startswith("prices-")), None)
        r.start("prices")
        r.until(lambda: "prices: open" in r.log("prices") and unread(), "the prices")
        begin, first = time.perf_counter(), unread()
        while (last := unread()) and time.perf_counter() - begin < seconds: time.sleep(0.02)
        print(f" the prices read {(first - last) / (time.perf_counter() - begin):.0f} sales a second, with {last} of them left")
        assert r.log("bank").count(": open") == 1, "the bank died"
        r.audit()


if __name__ == "__main__":
    args = sys.argv[1:]
    try:
        subprocess.run(["blood", "build", "--release", "taram.main", "-o", realm.PROGRAM], cwd=realm.HERE, check=True, stdout=subprocess.DEVNULL)
        if args[:1] == ["long"]: long(int(args[1]) if len(args) > 1 else 200000, int(args[2]) if len(args) > 2 else 500)
        else: main(float(args[0]) if args else 10, int(args[1]) if len(args) > 1 else 500)
    finally: shutil.rmtree(realm.WORK, ignore_errors=True)
