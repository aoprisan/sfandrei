#!/usr/bin/env python3
"""The whole realm on this machine with a derby, a merchant, quests, prices and a few pretend players, to look at. Runs until Ctrl-C, and nothing is kept.

    tools/show.py
"""
import os, random, shutil, subprocess, sys, threading
import realm
import monitor
import secrets

if __name__ == "__main__":
    subprocess.run(["blood", "build", "taram.main", "-o", realm.PROGRAM], cwd=realm.HERE, check=True, stdout=subprocess.DEVNULL)
    web = realm.WORK / "meadow"
    if "--web" in sys.argv:
        subprocess.run(["blood", "pkg", "fetch"], cwd=realm.HERE / "web", check=True)
        subprocess.run(["blood", "build", "meadow.main", "-o", web], cwd=realm.HERE / "web", check=True)
    stop = threading.Event()
    try:
        with realm.Realm("show", "bank", "world", "gate", "derby", "merchant", "quests", "contests", "prices", betting=20) as r:
            if "--web" in sys.argv:
                stop = monitor.Crowd(r.dir)
            crowd = [realm.Player(r, n) for n in ("ana", "ben", "cid")]
            for p in crowd:
                r.rich(p.name, 500, wood=50, plank=20)
                threading.Thread(target=realm.idle, args=(r, p, random.Random(), stop, 0.5), daemon=True).start()
            you = realm.Player(r, "you")
            if "--web" in sys.argv:
                admin = secrets.token_hex(16)
                print(f"Local admin key: {admin}", flush=True)
                threading.Thread(target=monitor.observe, args=(r, crowd, stop), daemon=True).start()
                env = dict(os.environ, GAME_KEY=you.key, GAME_PORT=str(r.door),
                           GAME_MONITOR=str(r.dir), GAME_ADMIN=admin)
                subprocess.run([web], env=env, check=True)
                sys.exit(0)
            site = f"http://127.0.0.1:{r.door}"
            print(f"""ana, ben and cid are at play, a merchant buys and sells, and there are quests and contests. You are `you`:

    curl {site}/wagers
    curl {site}/region/1/1
    curl {site}/market/wood
    curl {site}/prices/wood/minute
    curl -H 'Authorization: Bearer {you.key}' {site}/me
    curl -H 'Authorization: Bearer {you.key}' {site}/quests
    curl {site}/contests
    curl -H 'Authorization: Bearer {you.key}' -H 'Content-Type: application/json' -d '{{"id": "1", "x": 52, "y": 46}}' {site}/act/walk
    curl -H 'Authorization: Bearer {you.key}' -H 'Content-Type: application/json' -d '{{"id": "2", "x": 52, "y": 46, "n": 5}}' {site}/act/gather
    {realm.PROGRAM} ask {r.at('owner')} bank '"Audit"'

What everybody can hear over MQTT:
""", flush=True)
            subprocess.run(["mosquitto_sub", "-p", str(r.mqtt), "-v", "-t", "taram/wager/#", "-t", "taram/bar/#", "-t", "taram/market/#"])
    except KeyboardInterrupt: pass
    finally:
        stop.set()
        shutil.rmtree(realm.WORK, ignore_errors=True)
