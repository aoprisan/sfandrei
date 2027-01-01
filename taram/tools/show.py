#!/usr/bin/env python3
"""The whole realm on this machine with a derby, a merchant, quests, prices and a few pretend players, to look at. Runs until Ctrl-C, and nothing is kept.

    tools/show.py
    tools/show.py --web [GAME]     the page in a browser, for the meadow or another game file
"""
import json, os, pathlib, random, shutil, subprocess, sys, threading
import realm
import monitor
import secrets


def stand(r, p, game, dice, stop):
    """A player of a game that is not the meadow: goes to its market, if it has one, and trades there with whatever there is."""
    at = next((s for s in game.get("places", []) if s["kind"] == game.get("market")), None)
    if at: p.act("walk", x=at["x"], y=at["y"])
    while not stop.wait(1):
        good = dice.choice(game["goods"])
        lots = [x for x in p.sure(f"/auctions/{good}", None, None)[1]["lots"] if x["seller"] != p.name]
        match dice.randrange(4):
            case 0: p.act("auction", good=good, n=dice.randrange(1, 6), price=dice.randrange(1, 12), seconds=dice.randrange(20, 60))
            case 1 if lots: x = dice.choice(lots); p.act("bid", good=good, lot=x["lot"], price=x["next"])
            case 2: p.act("buy", good=good, n=1, price=dice.randrange(2, 9))
            case 3: p.act("sell", good=good, n=1, price=dice.randrange(2, 9))


if __name__ == "__main__":
    subprocess.run(["blood", "build", "taram.main", "-o", realm.PROGRAM], cwd=realm.HERE, check=True, stdout=subprocess.DEVNULL)
    web = realm.WORK / "meadow"
    if "--web" in sys.argv:
        subprocess.run(["blood", "pkg", "fetch"], cwd=realm.HERE / "web", check=True)
        subprocess.run(["blood", "build", "meadow.main", "-o", web], cwd=realm.HERE / "web", check=True)
    stop = threading.Event()
    path = next((pathlib.Path(a).resolve() for a in sys.argv[1:] if not a.startswith("-")), realm.GAME)
    game = json.loads(path.read_text())
    meadow = path == realm.GAME
    # Merchant, quests, contests and races have files of their own, for the goods of the meadow.
    roles = ("bank", "world", "gate", "prices") + (("derby", "merchant", "quests", "contests") if meadow else ())
    try:
        with realm.Realm("show", *roles, betting=20, game=path) as r:
            if "--web" in sys.argv:
                stop = monitor.Crowd(r.dir)
            crowd = [realm.Player(r, n) for n in ("ana", "ben", "cid")]
            for p in crowd:
                if meadow: r.rich(p.name, 500, wood=50, plank=20)
                else: r.rich(p.name, 500, **{g: 50 for g in game["goods"]})
                what, args = (realm.idle, (r, p, random.Random(), stop, 0.5)) if meadow else (stand, (r, p, game, random.Random(), stop))
                threading.Thread(target=what, args=args, daemon=True).start()
            you = realm.Player(r, "you")
            if "--web" in sys.argv:
                admin = secrets.token_hex(16)
                print(f"Local admin key: {admin}", flush=True)
                threading.Thread(target=monitor.observe, args=(r, crowd, stop), daemon=True).start()
                env = dict(os.environ, GAME_KEY=you.key, GAME_PORT=str(r.door), GAME_FILE=str(path),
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
