# taram: a backend for open-world games

*Tărâm*: the other realm in Romanian fairy tales. The third application on the same eight libraries, after sfandrei and usturoi. It is a
package of its own in `taram/`.

## What it is

A platform, not a game. It knows places, things that move, goods, money, markets and wagers. What the goods are called, how big the map is,
what grows and what can be made from it is in a **game file** (JSON). Behaviour that does not fit in a file is a **program next to the
platform** that talks to it over NATS, as the demo's `derby` does.

Out of scope: a client, fighting, chat, matchmaking, several machines, real money. Coins cannot be bought or cashed in, and there is no
interface for it.

## Processes (each under a draculea father)

    players ─HTTP─▶ gate ─NATS─▶ world ──JetStream──▶ bank
       ▲             │                                 ▲
       │             └────────────NATS─────────────────┤
       └──────MQTT◀── world, bank                derby ┘ (a game's own program: races)

- **gate**: HTTP for players. Stateless. The key of a player is HMAC(secret, name), so nothing is looked up. pricolici limits what is
  let in; money goes before walking when it is tight.
- **world**: the map is a grid of regions, one leikari actor each. It alone holds the entities in it. A tick every 100 ms moves them; the
  server decides the speed, players only say where they want to go. Crossing a border hands the entity to the neighbour's mailbox.
  Positions are soft state: a snapshot file every 2 s, and an atlas in memory from which a crashed region comes back.
- **bank**: everything of value. One process, one strigoi crypt. Nothing else writes it.
- **derby**: runs races between beasts, as entities in the world, and opens a wager for each. transilvania says how likely each one is
  to win. It uses only what any other game program could use.

## The bank

Every holder of value is an undead actor with a small state: `p.NAME` (wallet: coins and goods), `m.GOOD` (order book), `w.ID` (wager),
`treasury` (coins nobody has), `nature` (counts goods made and used up).

**Value moves only inside letters.** A wallet that pays takes the coins out of its state and puts them into the letter; strigoi writes both in
one go. So nothing can be paid twice or lost in between, without a transaction over two accounts. A command from outside carries an id,
and strigoi drops a letter whose id it has had. The wallet keeps its last 32 receipts, so a repeat gets the first answer.

- Coins: the whole supply is in the treasury at the start. Everything else is a transfer. An empty treasury pays no rewards.
- Goods: made by gathering and by recipes, used up by recipes. `nature` counts both.
- **Audit**: coins in all actors = supply, and for each good: held + offered = made − used. Checked when no letter is due.
- Market: limit orders for one good, price then time, at the price of the one that was there first. The value of an open order is in the
  book, so a buy never fails later for want of money. The rest of a better price comes back.
- Recipes: inputs and fee go at once, the outputs come after a time (`tell_at`).
- Wagers: a pool (parimutuel), so the house risks nothing. `open` names the outcomes, when betting closes and when the result must be there.
  `payout = stake + stake * (losers' pool − rake) / winners' pool`, rounded down; what is left goes to the treasury. A winner never gets less
  than the stake. If nobody backed the winner, or no result comes in time, everybody gets their stake back. A result that comes before the close is
  refused. The first result counts.
- All amounts are integers with upper limits, so that no product overflows.

Gathering: the region takes from the node, and publishes a grant with an id into a JetStream stream. The bank turns it into a letter and only then
acks. So if the bank is down the grants wait, and a repeat counts once. If the world dies between both, the goods are lost, never doubled.

## What each library does

| | |
|---|---|
| draculea | fathers of gate, world, bank and derby |
| leikari | an actor for each region |
| strigoi | the bank's actors, timers for recipes and wagers |
| skeyti | MQTT: regions, prices and odds go out to players as retained whole states; nothing comes in that way and nobody decides by it |
| vircolac | NATS requests between the processes, and JetStream for grants |
| kvisl | trades into bars (open, high, low, close, volume) |
| transilvania | the chance of each beast before a race |
| pricolici | who gets in at the gate |

## HTTP

`POST /join {name}` → key, once. Then with `Authorization: Bearer NAME.KEY`: `POST /act {id, do: walk|gather|order|cancel|make|bet, ...}`,
`GET /me`, `GET /region/X/Y`, `GET /market/GOOD`, `GET /wagers`. Commands that move value need an `id`.

## Checked by

- Pure tests and properties: random letters over random wallets, markets and wagers keep the audit true after every letter.
- `tools/realm.py`: the real processes with a crowd, with `kill -9` of each son in the middle, then the audit, and a repeat of old commands.
