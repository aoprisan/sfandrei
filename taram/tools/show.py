#!/usr/bin/env python3
"""The whole realm on this machine with a derby, a merchant, quests, prices and a few pretend players, to look at. Runs until Ctrl-C, and nothing is kept.

    tools/show.py
"""
import random, shutil, subprocess, threading
import realm

if __name__ == "__main__":
    subprocess.run(["blood", "build", "taram.main", "-o", realm.PROGRAM], cwd=realm.HERE, check=True, stdout=subprocess.DEVNULL)
    stop = threading.Event()
    try:
        with realm.Realm("show", "bank", "world", "gate", "derby", "merchant", "quests", "prices", betting=20) as r:
            crowd = [realm.Player(r, n) for n in ("ana", "ben", "cid")]
            for p in crowd:
                r.rich(p.name, 500, wood=50, plank=20)
                threading.Thread(target=realm.idle, args=(r, p, random.Random(), stop, 0.5), daemon=True).start()
            you = realm.Player(r, "you")
            site = f"http://127.0.0.1:{r.door}"
            print(f"""ana, ben and cid are at play, a merchant buys and sells, and there are quests. You are `you`:

    curl {site}/wagers
    curl {site}/region/1/1
    curl {site}/market/wood
    curl {site}/prices/wood/minute
    curl -H 'Authorization: Bearer {you.key}' {site}/me
    curl -H 'Authorization: Bearer {you.key}' {site}/quests
    curl -H 'Authorization: Bearer {you.key}' -H 'Content-Type: application/json' -d '{{"id": "1", "x": 52, "y": 46}}' {site}/act/walk
    curl -H 'Authorization: Bearer {you.key}' -H 'Content-Type: application/json' -d '{{"id": "2", "x": 52, "y": 46, "n": 5}}' {site}/act/gather
    {realm.PROGRAM} ask nats://127.0.0.1:{r.nats} bank '"Audit"'

What everybody can hear over MQTT:
""", flush=True)
            subprocess.run(["mosquitto_sub", "-p", str(r.mqtt), "-v", "-t", "taram/wager/#", "-t", "taram/bar/#", "-t", "taram/market/#"])
    except KeyboardInterrupt: pass
    finally:
        stop.set()
        shutil.rmtree(realm.WORK, ignore_errors=True)
