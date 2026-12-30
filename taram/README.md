# taram

A backend for open-world games: a map that many players share, goods that grow and can be made, a market, and wagers. The third application on the same eight libraries as [sfandrei](../README.md), after [usturoi](../usturoi/README.md).

The name: *tărâm*, the other realm, where people in Romanian fairy tales end up when they go down the wrong well.

It is a platform and no game. How big the map is, what grows, what can be made of it and how much money there is are in a [game file](games/meadow.json). Whatever does not fit into a file is a program next to the platform, like the races in `derby.blood`. The game itself is kept as small as possible: walk, gather, make, trade, bet.

It is a sample on a pre-alpha language. **Coins are play money**: nothing here buys them or pays them out, and wagers with real money would need a licence and a lot more than this.

## The first minutes

```sh
just show     # everything with three pretend players, and what to type to join them
just realm    # the same with crashes, checked by a script, in about a minute
```

Both need `mosquitto` with its clients and `nats-server`. `taram` without arguments says how to start each part by hand.

```sh
curl -H 'Content-Type: application/json' -d '{"name": "ana", "claim": "a secret of my own"}' $GATE/join        # {"name":"ana","key":"ana.5f3c…"}
curl -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' -d '{"id": "7", "x": 52, "y": 46, "n": 5}' $GATE/act/gather
```

| | |
|---|---|
| `POST /join` | `name`, `claim`. The first who comes with a name has it. The same claim gives the same key again. |
| `POST /act/walk` | `x`, `y`, in tiles. The server moves you, at the speed of the game. |
| `POST /act/gather` | `x`, `y`, `n`: up to 5 at once, from at most 2 tiles away, twice a second. |
| `POST /act/make` | `recipe`, `n` |
| `POST /act/buy`, `/act/sell` | `good`, `n`, `price`: stays in the book until it is met or taken back |
| `POST /act/cancel` | `good`, `order`: the id of the offer |
| `POST /act/bet` | `wager`, `pick` (from 0), `stake` |
| `GET /me` | coins, goods, and how the last 64 commands went |
| `GET /region/X/Y`, `/market/GOOD`, `/wagers` | what everybody may see, without a key |

**Every command but `walk` has an `id` that you choose. After 503, 504 or no answer at all, send the same again:** it happens once. An id is good for a week. After 429 you were too fast: a player has 4 commands a second that are written down, and 20 others. `200` is done, `202` under way, `409` refused, and `/me` tells how it ended.

The same news comes over MQTT, always as the whole state of a topic and retained: `taram/land/X/Y`, `taram/market/GOOD`, `taram/bar/GOOD` (prices in spans of 10 seconds), `taram/wager/ID`. Nothing comes in that way.

## Your own game

1. Write a game file. `taram` says what is wrong with it.
2. For everything else write a program in any language that can speak NATS. It sends JSON to `taram.bank` and `taram.world`, as [`words.blood`](words.blood) describes, and `taram ask` does the same from a shell:

```sh
taram ask $NATS world '{"Put": {"name": "dragon", "kind": "dragon", "x": 60, "y": 40, "speed": 3000}}'
taram ask $NATS bank '{"Give": {"gift": {"who": "ana", "id": "quest-1", "coins": 50, "goods": []}}}'
taram ask $NATS bank '{"Charge": {"who": "ana", "id": "toll-9", "coins": 5, "goods": []}}'
taram ask $NATS bank '"Audit"'
```

`Open` and `Result` run a wager, `Go`, `Remove`, `Where` and `See` are for the world. Gifts and charges have an id as well, and count once.

## The programs

```text
players ─HTTP─▶ gate ─NATS─▶ world ──JetStream──▶ bank
   ▲             │                                 ▲
   │             └────────────NATS─────────────────┤
   └──────MQTT◀── world, bank                derby ┘
```

- **bank** has everything of value, alone. **world** has the map. **gate** asks who somebody is, and keeps nothing but one secret. **derby** is a game's own program, and uses nothing that another one could not use.
- Each runs under a father who starts it again when it crashes or hangs, and gives up at the sixth death within a minute.

| Library | Here |
|---|---|
| strigoi | Wallets, markets and wagers are undead actors, so a letter with coins in it is delivered once, whoever dies when |
| leikari | An actor for each region of the map |
| draculea | The fathers |
| vircolac | Requests between the programs, and a stream for what was gathered while the bank is away |
| skeyti | News for the players over MQTT |
| kvisl | Trades into bars |
| transilvania | How likely each beast is to win, as a hint for those who bet |
| pricolici | Who gets in at the gate. When it is tight, money goes before walking |

## What holds, and is checked

`just realm` starts the real programs with real servers for each of these:

- **The money adds up.** 24 players do whatever they like while bank, world, gate and derby are killed 14 times. After every death, and at the end, all coins in wallets, markets, wagers and the treasury are as many as there were at the start, and of each good there is as much as was made less what was used up.
- **A command that is sent again does nothing again.** At the end of that run the last ones are all sent a second time, and no wallet changes.
- What was picked while the bank is away waits, through a crash of NATS as well, and comes in once.
- A program that hangs is replaced, after 5 seconds.
- A walk crosses the map, and a world that dies on the way throws nobody back by more than its last 2 seconds.
- A race is run and paid. If nobody reports a result in time, everybody gets the stake back, even if the bank was dead at that moment.
- Strangers who take the MQTT names of bank and world, or a player who sends commands as fast as they can, stop nobody else.
- 20 kinds of nonsense and wrong keys are refused by name, nobody dies of them, and of many newcomers at once only some are let in.

`blood test` has the same rules without the processes: random commands with a count after every step, and random crossings of borders with crashes in between.

Money rules that a player may want to know: an offer is paid when it is made, and never fails later. A buyer pays the price of the offer that was there first, and gets the rest back. Nobody can trade with themselves. When a side of a book is full with 200 offers, the worst gives way to a better one, and its owner gets everything back. All stakes of a wager are one pool: who was right gets the stake back and shares what the others lost, less the part of the treasury (5% in the meadow). So the house cannot lose, and a winner never gets less than the stake.

## What is missing

- **One machine, one bank.** The bank does one thing after the other and writes each to disk. Nobody measured how many players that is enough for.
- **Whoever reaches the NATS server is master of the realm.** Keep it on 127.0.0.1 or give it accounts. `tools/mosquitto.acl` lets players listen to MQTT and nothing else; without it they could publish lies there.
- **No TLS.** The gate listens on 127.0.0.1 only. Something in front of it has to do that, and to limit single addresses.
- **A key cannot be changed or taken away**, except all of them at once with a new secret. A new secret also makes all claims void, so everybody would lose their name.
- **Somebody can come as many players.** All newcomers together are held to 2 a second, and what they get for a welcome comes out of a treasury that ends. A game that minds sets `welcome` to 0.
- **The bank's folder grows.** One run had 40 MB after about 8000 commands. Ids are forgotten after a week, old wagers and players never, and nobody measured what the folder comes to in the end.
- **Many false players can still be a nuisance.** They can fill a wager, which takes 500 bets, and crowd the place where newcomers begin, which takes 500 bodies. It costs them stakes, and gives them nothing.
- **Where everybody stands is worth less than money**: it is written every 2 seconds, and what a patch had left can be up to that old after a crash.
- A map without walls: everybody walks straight ahead, and through everybody else.
- MQTT without TLS, so a password for it goes only to a server on this machine.
- The derby's model has learned from races that a script made up by the same rules. It shows that a model fits in, not that it knows anything about beasts.
- Out of scope: a client, fighting, chat, matchmaking.

## Files

- Pure: `game.blood` (the game file), `letters.blood` (what actors of the bank say to each other), `wallet.blood`, `market.blood`, `wager.blood`, `audit.blood`; `region.blood` and `atlas.blood` (the map); `words.blood` (what goes over NATS), `shown.blood` (over MQTT); `race.blood` (rules of the races).
- `vault.blood`: the bank on disk. `bank.blood`, `world.blood`, `gate.blood`, `derby.blood`: the programs. `herald.blood`: MQTT, with `outbox.blood` from sfandrei. `father.blood` and `pulse.blood`: as in usturoi.
- `tools/realm.py`: the checks. `tools/show.py`: the realm to look at. `model/train.py` makes the model and LightGBM's own answers; do not edit those by hand.
- [`DESIGN.md`](DESIGN.md): why it is built like this.

It is a package of its own, with its own `package.lock`, so sfandrei does not depend on anything here.
