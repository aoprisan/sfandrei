#!/usr/bin/env python3
"""How long do dishes stand and get cold until the last one of their order is done? The same rush for each PROGRAM, side by side.

    tools/cold.py PROGRAM...

The orders and how long each dish takes are the same every time. SEEDS says which rushes:
0-2 if not set.
"""
import concurrent.futures, os, pathlib, random, shutil, statistics, sys, time
sys.argv, programs = sys.argv[:1], [pathlib.Path(p).resolve() for p in sys.argv[1:]]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import orders, rush

SPEED = 200


def supper(program, seed):
    """36 orders of three apps, as fast as the door lets them in. Gives seconds of the kitchen: each dish's wait, and each order's time."""
    rnd = random.Random(seed)
    todo = {a: [{"id": f"{a}-{seed}x{n}", "app": a, "dishes": rnd.sample(rush.DISHES, rnd.randint(2, 4))} for n in range(12)] for a in ("owl", "bat", "fox")}
    with orders.Kitchen(f"{program.name}-{seed}", SPEED, program) as k:
        k.door()
        tickets = {}
        def bring(app):
            for o in todo[app]:
                while rush.knock(k.entrance, o)[0] != 202: time.sleep(.2)
        with concurrent.futures.ThreadPoolExecutor() as pool:
            jobs = [pool.submit(bring, a) for a in todo]
            k.until(lambda: tickets.update({t["id"]: t for t in k.rail()["tickets"] if t["served"]}) or len(tickets) == 36, "36 orders", 100)
            for j in jobs: j.result()
        assert len(k.jobs()) == sum(len(o["dishes"]) for a in todo.values() for o in a)
    cold = [(max(b["ended"] for b in t["bars"]) - b["ended"]) * SPEED / 1000 for t in tickets.values() for b in t["bars"]]
    return cold, [(t["served"] - t["came"]) * SPEED / 1000 for t in tickets.values()], [abs(t["served"] - t["ready"]) * SPEED / 1000 for t in tickets.values()]


if __name__ == "__main__":
    first, last = map(int, os.environ.get("SEEDS", "0-2").split("-"))
    seeds = range(first, last + 1)
    try:
        for p in programs:
            with concurrent.futures.ThreadPoolExecutor() as pool: runs = list(pool.map(lambda s: supper(p, s), seeds))
            cold, whole, off = ([x for r in runs for x in r[i]] for i in range(3))
            q = lambda xs: f"mean {statistics.mean(xs) / 60:.1f}, half within {statistics.median(xs) / 60:.1f}, 9 in 10 within {statistics.quantiles(xs, n=10)[8] / 60:.1f}, worst {max(xs) / 60:.1f}"
            print(f"{p.name}, minutes of the kitchen, {len(whole)} orders\n  a dish stands:     {q(cold)}\n  an order takes:    {q(whole)}\n  off the first plan: {q(off)}")
    finally: shutil.rmtree(orders.WORK, ignore_errors=True)
