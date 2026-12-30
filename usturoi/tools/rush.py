#!/usr/bin/env python3
"""Pretends to be the three apps at supper time, for SECONDS. bat sends as fast as it can and never waits; owl and fox come back when
the door tells them to.

    tools/rush.py PORT SECONDS
"""
import collections, concurrent.futures, json, random, sys, time, urllib.error, urllib.request

DISHES = ["steak", "fries", "salad", "burger", "hummus", "pizza", "falafel", "tiramisu"]


def knock(port, order, headers=None):
    """Brings an order to the door. Gives the HTTP status and the seconds to wait."""
    body = order if isinstance(order, bytes) else json.dumps(order).encode()
    r = urllib.request.Request(f"http://127.0.0.1:{port}/order", body, {"Content-Type": "application/json", **(headers or {})})
    try: return urllib.request.urlopen(r, timeout=5).status, 0
    except urllib.error.HTTPError as e: return e.code, int(e.headers.get("Retry-After") or 0)


def app(port, name, pause, polite, end, dishes=None):
    """Sends orders until `end`. Gives the ids that are in, and how often the door said what."""
    rnd, said, inside, n = random.Random(name), collections.Counter(), [], 0
    run = f"{time.time_ns() // 10**6 % 10**8:08}"
    while time.time() < end:
        n += 1
        order = {"id": f"{name}-{run}-{n}", "app": name, "dishes": dishes or rnd.sample(DISHES, rnd.randint(1, 3))}
        while time.time() < end:
            try: status, wait = knock(port, order)
            except OSError: status, wait = "no answer", 0.5
            said[status] += 1
            if status == 202: inside.append(order["id"])
            # After no answer or a 504 the order may be in, so it goes again with the same id.
            if status == 202 or status == 503 and not polite: break
            time.sleep(min(wait, max(0, end - time.time())))
        time.sleep(pause)
    return inside, said


def rush(port, seconds, dishes=None):
    end = time.time() + seconds
    with concurrent.futures.ThreadPoolExecutor() as pool:
        jobs = {n: pool.submit(app, port, n, pause, polite, end, dishes) for n, pause, polite in (("owl", 2.5, True), ("bat", .05, False), ("fox", 2.5, True))}
        return {n: j.result() for n, j in jobs.items()}


if __name__ == "__main__":
    for name, (inside, said) in rush(int(sys.argv[1]), float(sys.argv[2])).items(): print(f"{name}: {len(inside)} orders in, answers {dict(said)}")
