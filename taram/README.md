# taram

A backend for open-world games: a map that many players share, goods that grow and can be made, a market, auctions, and wagers. The second application on the same eight libraries as [sfandrei](../README.md).

The name: *tărâm*, the other realm, where people in Romanian fairy tales end up when they go down the wrong well.

It is a platform and no game. How big the map is, what grows, what can be made of it and how much money there is are in a [game file](games/meadow.json). Whatever does not fit into a file is a program next to the platform, like the races in `derby.blood`, the merchant in `merchant.blood`, the quests in `quests.blood`, the contests in `contests.blood` and the price history in `prices.blood`. The game itself is kept as small as possible: walk, gather, make, trade, bet.

It is a sample on a pre-alpha language. **Coins are play money**: nothing here buys them or pays them out, and wagers with real money would need a licence and a lot more than this.

## The first minutes

```sh
just play     # the browser game at http://127.0.0.1:8081/, or another game: just play games/valley.json
just show     # everything with three pretend players, a merchant, quests, contests and a price history, and what to type to join them
just realm    # the same with crashes, checked by a script, in about a minute
just storm    # random deaths for 45 seconds, or as many as you say
```

All four need `mosquitto` with its clients and `nats-server`. `taram` without arguments says how to start each part by hand.

`just play` starts a temporary Meadow world. Select the tree, wait for the pawn to arrive, then gather wood. Two wood and one coin make three planks. The board shows 25 destinations near home. Market buttons place single-unit wood orders at the displayed price. Unfilled orders can stay on the book.

Below them are the **auctions of every good**. Choose what to sell from what you have, how many, the lowest price for all of it, and for how long. The open auctions of all goods are in one list, the one that ends first on top, and can be filtered by good. You can only bid with what you have beyond the coins that everybody gets for coming, so sell something first. If the bank refuses an auction, its reason stands at the form.

`just play games/valley.json` plays another game file. Goods, recipes and places come from the file. Only the meadow has a drawn map, and any other game has a button for each place. In the valley you trade at the market only, and the page shows the way there. Merchant, quests, contests and races have files of their own for the meadow, so they are not in other games.

Each open page makes at most seven requests a second, however many goods the game has: two of them read auctions, first of the good that you look at and then of the others in turn. So with many goods the list is a little behind, and the bank refuses a bid that somebody has beaten.

Open [Admin](http://127.0.0.1:8081/admin) and enter the separate admin key printed by `just play`. Set `WEB_PORT` to change the browser port. The local monitor reports supervisor status and observed process lives, samples simulated commands roughly once a second, and checks the bank and wood prices roughly every ten seconds. Audit timing includes the local command round trip. Admin can pause or resume the three simulated players after confirmation. Other services and human players continue. The monitor retains up to 80 events and 60 samples per chart in the temporary world.

[Libraries](http://127.0.0.1:8081/admin/flows) shows the way of data through the eight libraries. The monitor counts messages on NATS by subject and on MQTT by topic, and never reads what is in them. It counts the answers of the gate for the three simulated players only, and a no with 503 can also mean that a program is away.

The local demo shares the player `you` across tabs. Its key stays in the server process. Ctrl-C ends the demo and discards progress. The Dreyri UI lives in `web/`, with its own lockfile. Run `cd web && blood pkg fetch && blood test` to check it.

```sh
curl -H 'Content-Type: application/json' -d '{"name": "ana", "claim": "a secret of my own"}' $GATE/join        # {"name":"ana","key":"ana.5f3c…"}
curl -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' -d '{"id": "7", "x": 52, "y": 46, "n": 5}' $GATE/act/gather
```

| | |
|---|---|
| `POST /join` | `name`, `claim`. The first who comes with a name has it. The same claim gives the key again. |
| `POST /key` | `name`, `claim`, `key`. Ends this key and answers with the next one, for whoever fears that somebody else has it. The same again ends nothing more. |
| `POST /act/walk` | `x`, `y`, in tiles. The server moves you, at the speed of the game. |
| `POST /act/gather` | `x`, `y`, `n`: up to 5 at once, from at most 2 tiles away, twice a second. |
| `POST /act/make` | `recipe`, `n`: up to 8 things at the same time, and each takes as long as its recipe says, up to a week |
| `POST /act/stop` | `order`: the id of the `make`. Takes it back before it is ready, with all that it took and the fee |
| `POST /act/buy`, `/act/sell` | `good`, `n`, `price`: stays in the book until it is met or taken back |
| `POST /act/cancel` | `good`, `order`: the id of the offer |
| `POST /act/auction` | `good`, `n`, `price`, `seconds`: all of it goes to the best bid, and back to you if nobody bids `price` or more. 10 seconds to a day, and up to 3 at once for each good. It cannot be taken back |
| `POST /act/bid` | `good`, `lot`, `price` for all of it: at least 5% more than the last bid. Whoever is outbid has their coins back at once. A bid in the last 10 seconds makes it 10 seconds longer |
| `POST /act/bet` | `wager`, `pick` (from 0), `stake` |
| `POST /act/pay` | `to`, `coins`: to another player, out of what you have beyond your welcome |
| `GET /me` | coins, goods, how the last 64 commands went, how much you `can_pay` to others, the last 16 payments that you `got`, and what you have in the making: `works`, with `due` in milliseconds since 1970 and `left` in milliseconds by the clock of the bank |
| `GET /quests` | every quest, how far you are, and what it brings |
| `GET /contests` | who leads in each contest, how long it still is, and who won the last round, without a key. With one also your own place |
| `GET /prices/GOOD/SPAN` | what a good has cost, in bars of a `minute`, an `hour` or a `day`, without a key |
| `GET /region/X/Y` (with its places), `/market/GOOD`, `/auctions/GOOD`, `/wagers` | what everybody may see, without a key |

**Every command but `walk` has an `id` that you choose. After 503, 504 or no answer at all, send the same again:** it happens once. An id is good for a week. After 429 you were too fast: a player has 4 commands a second that are written down, and 20 others. `200` is done, `202` under way, `409` refused, and `/me` tells how it ended. If it was refused only because you are at the wrong place, the answer says where the next one is, and the same id still works there.

The same news comes over MQTT, always as the whole state of a topic and retained: `taram/land/X/Y`, `taram/market/GOOD`, `taram/auction/GOOD`, `taram/bar/GOOD` (prices in spans of 10 seconds), `taram/wager/ID`. Nothing comes in that way.

## Your own game

1. Write a game file. `taram` says what is wrong with it. [`valley.json`](games/valley.json) is a second one, with **places**: planks are made only at a sawmill and traded only at the market. `at` in a recipe and `market` name the kind of place, and there may be several of a kind. Without them everything goes anywhere, as in the meadow.
2. For everything else write a program in any language that can speak NATS. It sends the JSON of [`words.blood`](words.blood) to the subject that [`rights.blood`](rights.blood) names for it, such as `taram.bank.give.quests`, and `taram ask` does the same from a shell:

```sh
taram ask $NATS world '{"Put": {"name": "dragon", "kind": "dragon", "x": 60, "y": 40, "speed": 3000, "reach": 5}}'
taram ask $NATS bank '{"Give": {"gift": {"who": "ana", "id": "quest-1", "coins": 50, "goods": []}}}'
taram ask $NATS bank '{"Charge": {"who": "ana", "id": "toll-9", "coins": 5, "goods": []}}'
taram ask $NATS bank '"Audit"'
```

`Open` and `Result` run a wager, `Go`, `Remove`, `Where`, `See` and `Near` are for the world. Gifts and charges have an id as well, and count once within a week.

**A budget** keeps a program with a bug from giving away the treasury. `Fund` says how much the treasury has put in all in all, so the same again changes nothing, and a `Give` with a budget is refused when there is not enough left:

```sh
taram ask $NATS bank '{"Fund": {"name": "quests", "total": 5000}}'
taram ask $NATS bank '{"Give": {"gift": {"who": "ana", "id": "quest-1", "coins": 50, "goods": [], "budget": "quests"}}}'
```

Without a budget the coins still come out of the treasury, as before.

**Merchant, quests and contests wait until the owner has given them their budget**, before or after they start:

```sh
taram grant $NATS games/stall.json     # its budget, its wallet and its first goods
taram grant $NATS games/quests.json    # its budget
taram grant $NATS games/contests.json  # its budget
```

The same again brings nothing, unless the file says a larger budget now.

## Accounts

Without accounts, whoever reaches the NATS server is master of the realm. [`tools/nats.conf`](tools/nats.conf) has one for each program and one for the owner, and says how to start the server with it. A `-` in place of the address takes it from `NATS_URL`, so that no password stands in the list of processes:

```sh
NATS_URL=nats://merchant:$MERCHANT_PASSWORD@127.0.0.1:4222 taram merchant - games/stall.json
```

| Account | May |
|---|---|
| `gate` | act for every player and look, but give nothing |
| `derby` | open and settle wagers called `race-…`, and move things called `lane-…` |
| `merchant` | trade with its own wallet, and give coins out of its own budget |
| `quests` | give coins out of its budget, and goods |
| `contests` | give coins out of its budget, and no goods |
| `prices` | read the news and answer |
| `world` | say who found what |
| `bank` | hear what the bank is asked, and tell the news |
| `owner` | ask for everything, which includes budgets, charges, audit and backup |

- The subject says what is asked and about whom. The server checks who may use it, and bank and world refuse a request that says something else than its subject.
- **Every program can read the answers to the others**, because all of them come to `_INBOX`. It cannot ask or answer in their name.
- **A program that gives goods can give any number of them.** Only coins have budgets. And `world` can say that somebody found anything, coins included.
- NATS goes without TLS here, so a password goes only to a server on this machine.

**The news** tells programs what happened in the bank: who joined and was welcomed, found, made, sold, paid, staked or won something, and what programs gave and took. It is the JetStream stream `TARAM_NEWS`, with a subject for each kind, such as `taram.news.sold`. Read it with a durable consumer of your own:

```json
{"n":118,"at":1798630000000,"fact":{"Sold":{"good":"plank","n":4,"price":10,"seller":"ana","buyer":"bob"}}}
```

- **No fact gets lost and none is made up**: each is written in one go with the change that it tells of, and waits on the bank's disk until the stream has it. The stream keeps a week, and at most 1 GB.
- `n` counts all facts without a gap. After a crash one may come again, with the same `n`. So use it, or something in the fact, as the id of whatever you do because of it, and nothing happens twice. [`merchant.blood`](merchant.blood) does it like that.
- What happens on the map is not in it, except what was gathered.

**Who comes and who goes** is in a second stream, `TARAM_SEEN`, from the world. A toll, a trap or a shop that greets needs nothing else:

```json
{"at":1798630000000,"sight":{"Came":{"who":"ana","to":{"Place":{"kind":"market","x":32,"y":44}}}}}
{"at":1798630004000,"sight":{"Left":{"who":"ana","to":{"Thing":{"name":"dragon"}}}}}
```

- The world tells it of every place in the game file, and of every thing that was `Put` with a `reach` in tiles, also while it moves. It looks four times a second, so somebody who only brushes a small place may be missed.
- **`"Began"` means: forget who is where.** The world says it when it starts, and when it is not sure that its last words arrived. After it everybody who is somewhere comes again. So the same visit can be told twice, and whoever gives something for it uses an id. If somebody came and left while the world was dead, nobody hears of it.
- Whoever begins to listen later asks `Near` who is there already. The stream keeps a day.

**The merchant** always buys and sells, by [its file](games/stall.json), so that the first player finds a market. The more it has of a good, the less it pays, and nobody can earn anything by selling to it and buying back. Whoever sells it something gets a small present, once a week. It has a budget like every other program, and can go broke. New wares belong at the end of the file: its offers go by the place in the list.

**Quests** need no program of your own, only [a file](games/quests.json). `taram quests` follows the news, counts, and gives the rewards:

```json
{"name": "carpenter", "title": "Saw 6 planks", "deed": "Make", "good": "plank", "n": 6, "coins": 30, "after": "first-wood"}
```

- `deed` is `Find`, `Make`, `Sell`, `Buy` or `Visit`. Without a `good` any will do. A `Visit` has a `place` instead: a kind of place in the game file, or `thing:dragon`. Whoever stands there already when an earlier quest ends has to come again. The reward is `coins`, `goods` or both.
- `every` is `Once`, `Day` or `Week`: days begin at midnight UTC, weeks on Monday. `after` names a quest further up that has to be done first.
- Players take no quest: whatever they do counts for all that are open to them, and gifts from programs do not count. `skip` lists those who are no players, such as a merchant.
- The coins come out of the budget of the file. When it is empty rewards wait, and `/quests` says `owed`. Raise `budget`, start the quests again, and they are paid.
- The first start counts what is still in the news, so up to a week back. Change what you like in the file, but keep the `name` of a quest, because everybody's progress goes by it.

**Contests** need only [a file](games/contests.json), too. `taram contests` follows the news and pays whoever did the most by the end of a round:

```json
{"name": "sellers", "title": "Sell the most planks by six in the evening, UTC", "deed": "Sell", "good": "plank", "every_s": 86400, "from_s": 64800, "prizes": [100, 50, 25]}
```

- `deed` is `Find`, `Make` or `Sell`. Rounds follow each other: this one takes a day (`every_s`) and begins 64,800 seconds after midnight UTC (`from_s`). With a week, day 0 is a Thursday. `prizes` are coins for the first, the second and so on, 10 at most.
- **What you buy counts against what you sell**, so `Sell` needs a `good`. Two friends who sell the same planks to each other get nowhere. Whoever has bought more than sold begins the next round with that behind them, so taking turns does not help either.
- **A round ends with the next thing that happens in the realm after its time**, and not by a clock. Only then is it sure that the bank has told of everything before it. Until then `/contests` says `over`, and nobody has won yet.
- With the same number the first who had it is better. Players do not enter: whatever they do counts, except for those in `skip`.
- A contest begins to count when the program first starts with it, and again when its `deed`, `good` or times change. Title and prizes can change at any time. When the budget is empty, prizes wait until you raise it.

**The price history** needs neither a program nor a file of your own. `taram prices` follows the news of every sale, and a game can draw a chart from it:

```json
{"good":"wood","span":"hour","bars":[{"at":1798628400000,"open":5,"high":9,"low":2,"close":4,"volume":40}]}
```

- It keeps the last 240 minutes, 336 hours and 366 days in which a good was sold: at least 4 hours, 2 weeks and a year. **A span without a sale has no bar**, so a chart carries the last `close` on.
- `at` is where a bar begins, in milliseconds since 1970, and days begin at midnight UTC. The oldest comes first, and the last may not be over yet. The bars over MQTT look the same, so a client can go on with those.
- `volume` counts pieces. All sales are in it, also those of the merchant.
- The first start counts what is still in the news, so up to a week back. After that it may be away for as long as the stream keeps the news, and misses nothing.

**The book** says where coins and goods come from and where they go, for each day and each reason. The same program keeps it, and only the owner can ask:

```sh
taram book $NATS 7      # the last 7 days in which something happened, 31 at most
```

```text
day         what   why             came in  went out
2026-12-31  coins  made            0        184
2026-12-31  coins  reward quests   420      0
2026-12-31  coins  wager           0        61
2026-12-31  coins  welcome         4800     0
2026-12-31  wood   found           913      0
2026-12-31  wood   made            0        368
```

- There are tabs between the columns, so a spreadsheet can read it. `book.json` in the folder of `prices` has the last 366 days.
- **Coins come out of the treasury and the budgets**: `welcome`, `reward`, which is the owner's, and `reward NAME` for each budget. They go back by `made`, the fees of recipes, `charged`, and `wager`, the part of the treasury. Goods come out of nothing: `found`, `given` and `made`. They end when something is `made` of them, or `charged`.
- What players hand to each other is not in it, so buying and selling is not either. A merchant counts as a player, and its first coins are `reward merchant`.
- **Came in less went out is what is out there now**, if the book has heard all news: `held` and `goods` in the `Audit`. If it has not, `taram book` says how many facts are missing. News of a bank before 0.16.0 does not tell welcomes, fees and what recipes took, so days before the upgrade are not complete, and nothing in the table says so.
- A recipe counts when its goods are ready, with what it took. Days begin at midnight UTC.

## The programs

```text
players ─HTTP─▶ gate ─NATS─▶ world ──JetStream──▶ bank
   ▲             │                                 ▲
   │             └────────────NATS─────────────────┤
   └──────MQTT◀── world, bank      derby, merchant ┘   bank ──JetStream──▶ news for programs
             quests, contests, prices
```

- **bank** has everything of value, alone. **world** has the map. **gate** asks who somebody is, and keeps nothing but one secret. **derby**, **merchant**, **quests**, **contests** and **prices** are a game's own programs, and use nothing that another one could not use.
- Each runs under a father who starts it again when it crashes or hangs, and gives up at the sixth death within a minute.

| Library | Here |
|---|---|
| strigoi | Wallets, markets, auction houses and wagers are undead actors, so a letter with coins in it is delivered once, whoever dies when |
| leikari | An actor for each region of the map |
| draculea | The fathers |
| vircolac | Requests between the programs, a stream for what was gathered while the bank is away, and one for the news |
| skeyti | News for the players over MQTT |
| kvisl | Trades into bars |
| transilvania | How likely each beast is to win, as a hint for those who bet |
| pricolici | Who gets in at the gate. When it is tight, money goes before walking |

## Backup, and the way back

```sh
taram backup $NATS monday      # while everything runs
```

Prices, contests, quests and the bank each copy their folder to `FOLDER.backups/monday`, in this order, and the command says how each went. It ends with 1 if one of them could not. Only contests may be away, because a realm can do without them: then it says `contests 503`, so look at that line if you have some. Every copy is from one moment between two commands, and the bank's has all that it had said yes to. The bank waits some 15 ms for it, measured with 30 MB and with 700 files of 5.3 GB, because large files are only linked.

- **Carry the copies to another disk.** The links save nothing if this one breaks. `cp -r` does, also while the bank runs: a finished copy never changes.
- **A key that was ended after the backup is good again.** The bank does not know any more that somebody ended it. So tell your players to ask for a new one with `POST /key`. Whose key came after the backup gets the good one with `POST /join`.
- **Keep the gate's `secret` with them**, once. Without it nobody gets back into their account. The world's map is worth less: without it everybody stands at home.
- A copy takes hardly any room at first, but it holds on to files that the bank would otherwise give back. Delete old ones yourself, as folders.

To go back to one:

1. Stop all programs. NATS and Mosquitto stay.
2. `taram forget-news $NATS`. The stream has facts that the old bank knows nothing of, with numbers that it will give to others. It refuses while a bank answers.
3. Move the folders of bank, quests, contests and prices away, and put the copies **of the same name** in their place. If you made none of one of the last three, begin with a new folder there.
4. Start everything, and ask for the `Audit`.

Whatever happened after the backup is gone, for everybody. Quests, contests and prices were copied a moment before the bank, so they can miss a few facts of that moment. And a program of your own that remembers the `n` of the news has to forget it as well.

## What holds, and is checked

`just realm` starts the real programs with real servers for each of these:

- **The money adds up.** 24 players do whatever they like while all eight programs are killed, 29 times in all. After every death, and at the end, all coins in wallets, markets, wagers and the treasury are as many as there were at the start, and of each good there is as much as was made less what was used up.
- **A yes stays.** The bank is killed right after it has answered, 6 times, and 8 times while 60 ask at once and have only heard some of their answers. What it said yes to is there. Without a flush all of it was lost. A test also cuts the power at each write to a made-up disk, because a kill comes too late to notice a flush that is a moment behind the answer.
- **A command that is sent again does nothing again.** At the end of that run the last ones are all sent a second time, and no wallet changes.
- **A welcome cannot be given away.** A hundred false names try to pay one coin of it to somebody, also after an order that they took back, and nobody gets anything. Payments happen once, whoever died when.
- **The news tells the same story as the wallets.** After that run its numbers have no gap, and each player has as much stone as the news says. Everybody who sold something to the merchant was greeted once, whoever died when.
- **Quests count what the news says, and pay once.** In the same run each player's progress and rewards are compared with a count of the news by the script. Rewards also come once when the bank is dead at that moment, and when all news is read a second time.
- **Contests pay who the news says, once.** In the same run a script judges every round again from the news, and the prizes that the bank paid have to be exactly those. Another check has two friends who sell to each other, a bank that is dead when the time is up, and a fact that is lost.
- **The price history is what the news says.** In the same run, and in one where its files or the stream are lost, a script counts every bar again from the news. If the news suddenly counts from the start, because the bank is a new one, the history stops and says so.
- **The book is what the news says, and what the bank has.** The script counts it a second time from the news, and what came in less what went out has to be exactly the coins and goods in the bank's audit. That is so after all deaths of the same run, and at the end of every storm.
- In a game with places nobody makes or trades anything elsewhere, and a new life of the world has not forgotten who stands where. Whatever is tied to no place works without the world.
- **Whoever listens to who comes and goes is right in the end.** Eight players walk between places while the world is killed three times and the stream is deleted. Then a listener knows exactly who is where, and everybody who came to the market has the reward for it once.
- A budget pays what is in it and no coin more. If the stream is gone, the bank goes on, and the news waits for a new one.
- What was picked while the bank is away waits, through a crash of NATS as well, and comes in once.
- **An hour of work outlives the bank.** It is there after each death, and whoever takes it back gets all of it, once, even if the bank dies right after its yes. The crowd starts and stops things in every storm as well.
- A program that hangs is replaced, after 5 seconds.
- A walk crosses the map, and a world that dies on the way throws nobody back by more than its last 2 seconds.
- A race is run and paid. If nobody reports a result in time, everybody gets the stake back, even if the bank was dead at that moment.
- Strangers who take the MQTT names of bank and world, or a player who sends commands as fast as they can, stop nobody else.
- **A realm goes back to a backup.** It is taken while 12 players play. Later all of it goes back: the audit is right, a player has exactly the stones that the news had told of up to that moment, a key that ended later is good again until it is ended once more, and quests and prices count on.
- **Each account can do what it is for and nothing else.** Every account tries every kind of request, and what it may is written down a second time in the script. Requests under the subject of something else are refused. All other checks run with these accounts as well, and fail if one of them lacks something.
- **A stolen key is dead after one call of its owner**, who keeps name, coins and goods. A thief who has the key and not the claim can change nothing about it, and uses up none of the owner's tries. It stays dead when bank and gate die, and while the bank is away. In the storm, too, players change their keys all the time.
- 20 kinds of nonsense and wrong keys are refused by name, nobody dies of them, and of many newcomers at once only some are let in.

`just storm` has no script. While 24 players do whatever they like, it kills, freezes and stops all eight programs, their fathers and both servers at random, and half of it is for the bank, most often in the middle of a pile of work. After most strikes the bank has to add up, at the first answer. In the calm at the end, and every ten minutes in a long storm, everything is counted as in `just realm`, each gift and each find must have arrived exactly once, and a new realm begins. It also takes backups, some while the bank is being killed, and in the end another bank has to add up on the last one. CI has 45 seconds of it and every night an hour. If it fails it prints its seed: `just storm 45 SEED` gives a similar storm. **It warns that the bank's folder is over 100 MB, and in a long storm that is so**: see below.

Three guarantees were taken out one at a time to see it fail: that a new life delivers the letters that were on their way, that a find is confirmed only after it is on disk, and that a find that comes twice counts once.

`blood test` has the same rules without the processes: random commands with a count after every step, and random crossings of borders with crashes in between.

Money rules that a player may want to know: you can also bid only with what you have beyond those coins. you can give away only what you have beyond the coins that you got for coming, and those you can only spend. A payment is final. An offer is paid when it is made, and never fails later. A buyer pays the price of the offer that was there first, and gets the rest back. Nobody can trade with themselves. When a side of a book is full with 200 offers, the worst gives way to a better one, and its owner gets everything back. All stakes of a wager are one pool: who was right gets the stake back and shares what the others lost, less the part of the treasury (5% in the meadow). So the house cannot lose, and a winner never gets less than the stake.

## What is missing

- **One machine, one bank.** The bank does one thing after the other and writes each to disk. See below for how much that is.
- **Without [accounts](#accounts), whoever reaches the NATS server is master of the realm.** `tools/mosquitto.acl` lets players listen to MQTT and nothing else; without it they could publish lies there.
- **No TLS.** The gate listens on 127.0.0.1 only. Something in front of it has to do that, and to limit single addresses.
- **A claim cannot be changed**, and neither can the gate's secret: a new one would end all keys and make all claims void, so everybody would lose their name. Whoever knows the claim has the account.
- **With several gates, one that has not changed a key itself may still let it walk, gather and look at quests** for up to 2 seconds. Nothing leaves the account that way. Trade and payments stop at once at every gate.
- **Somebody can come as many players.** All newcomers together are held to 2 a second, and what they get for a welcome comes out of a treasury that ends. They cannot pay it to one of them, but they can buy worthless things from that one at a high price, if nobody else offers the same for less, or lose bets to them. And what quests and merchants give them is theirs, so it can be paid on. A game that minds sets `welcome` to 0 and keeps such rewards small.
- **The bank keeps every wager and every player for good.** What they replace takes no room for long: after 200,000 commands of 500 players the folder had 25 MB, and never more than 44. Ids are forgotten after a week, old wagers and players never.
- **An auction is between two players.** It draws no price in the history, and quests do not count it. Contests do, as a sale.
- **Many false players can still be a nuisance.** They can fill an auction house, which takes 34 of them with 3 things each, until the longest auction ends after a day. They can fill a wager, which takes 500 bets, and crowd the place where newcomers begin, which takes 500 bodies. It costs them stakes, and gives them nothing.
- **Where everybody stands is worth less than money**: it is written every 2 seconds, and what a patch had left can be up to that old after a crash.
- **A place counts only for players.** Programs speak to the bank directly, so a merchant trades from nowhere. And only the moment of the command counts: an offer stays in the book when its owner walks away.
- **Two friends can sell the same wood to each other** until a quest for selling is done. It brings them the reward once in each round and no more, so do not make such a reward large.
- **Two friends can draw any price they like**, by selling to each other. Nobody can do it alone. So a price in the history says what was paid, and not what a thing is worth.
- **A price history that is away for longer than a week has a hole**. The bars do not say so, but the book counts the facts that it never heard. If it is killed in the same second in which the stream is lost, that second is lost, too. With a new bank it needs a new folder, and the news a new stream.
- **Quests that are away for longer than a week miss something**, because the stream keeps no more. And their folder belongs to the bank's: with a new bank the numbers of the news begin again, so begin with a new folder for the quests as well.
- **A contest of sellers does not ask who buys.** Somebody with several players can sell to them. They then hold the goods for good, so it brings no more than selling to anybody else, but it needs no honest buyer.
- **A round in which news was lost is void**, and nobody wins it: `/contests` says `void`. That happens when the contests are away for longer than a week, or the stream is lost. Like the quests they need a new folder with a new bank.
- A map without walls: everybody walks straight ahead, and through everybody else.
- MQTT without TLS, so a password for it goes only to a server on this machine.
- The derby's model has learned from races that a script made up by the same rules. It shows that a model fits in, not that it knows anything about beasts.
- Out of scope: a client, fighting, chat, matchmaking.

## How much one bank can take

Measured with `just load` on a shared virtual machine with 4 cores, where an fsync takes 0.1 to 0.2 ms: 500 players who trade, make and take back, sent straight to the bank. Release build, 5 seconds each, three runs with each strigoi in turns, on 31 December.

On 1 January what waits began to share a flush, up to 32 commands. Three runs of 3 seconds each with and without it, in turns, on a faster machine than the table below:

| Commands on their way at once | A flush for each command (0.19.0) | A flush for all that wait |
|---|---|---|
| 1 | 1085 to 1171 a second, half within 0.9 ms | 1014 to 1200, half within 0.9 ms |
| 8 | 838 to 957, half within 8 to 9 ms | 1488 to 1743, half within 4 to 5 ms |
| 32 | 827 to 953, half within 33 to 37 ms | 1572 to 1694, half within 17 to 19 ms |

It slows down somewhat later: a run of 100,000 commands with 32 at once began with 1824 a second and was at 1185 to 1254 from 70,000 on, with tests running beside it. The folder never had more than 40 MB.

And before that, on 31 December:

| Commands on their way at once | strigoi 0.7.4 | strigoi 0.8.0, one flush for all letters of a command |
|---|---|---|
| 1 | 260 to 411 a second | 540 to 631 a second, half within about 1.6 ms |
| 8 | 266 to 349 | 544 to 618, half within 12 to 14 ms |
| 32 | 228 to 323 | 479 to 567, half within 54 to 65 ms |

The same machine was up to a third faster on other days, so only numbers of one day can be compared. By the numbers of 31 December, a bank would be busy with some 2400 players who each do something every 5 seconds. That is arithmetic, not a test: gate and world were not part of it, and another disk gives other numbers.

With strigoi 0.8.0 a command made some 3 flushes, where it had made 9, counted with 32 at once and before they shared any. The [roadmap](../ROADMAP.md) says where the rest of the time goes.

The quests read about 1200 facts a second, measured on another day with the news that this test leaves behind. The bank made no more than some 400 commands a second then, so they keep up. `taram prices` reads about 2200 facts a second, measured twice. Before it kept the book it read only sales, and 4100 to 4800 of them.

`tools/load.py long` sends 200,000 commands, looks at the folder all the while, and fails if it ever has 200 MB. It takes some 14 minutes.

A wager with 3000 bets is paid out in about 0.2 seconds, and nobody else is served meanwhile.

## Files

- Pure: `game.blood` (the game file), `letters.blood` (what actors of the bank say to each other), `wallet.blood`, `market.blood`, `auction.blood`, `wager.blood`, `budget.blood`, `audit.blood`; `news.blood` (what happened); `region.blood` and `atlas.blood` (the map), `sight.blood` (who comes and goes); `words.blood` (what goes over NATS), `rights.blood` (under which subject), `shown.blood` (over MQTT); `race.blood` (rules of the races); `stall.blood` (the merchant's prices); `quest.blood` (what counts for a quest); `contest.blood` (who wins a contest); `price.blood` (the bars of the price history); `book.blood` (what came in and went out).
- `vault.blood`: the bank on disk. `backup.blood`: a copy of a folder while its program runs. `bank.blood`, `world.blood`, `gate.blood`, `derby.blood`, `merchant.blood`, `quests.blood`, `contests.blood`, `prices.blood`: the programs. `herald.blood`: MQTT, with `outbox.blood` from sfandrei. `grant.blood`: what the owner gives to merchant, quests and contests. `father.blood`: starts each program, and again when it dies or hangs. `pulse.blood`: who of its loops still works, asked before every beat.
- `tools/nats.conf`, `tools/mosquitto.acl`: the accounts. `tools/realm.py`: the checks. `tools/storm.py`: random deaths. `tools/show.py`: the realm to look at. `tools/load.py`: how much the bank can take. `model/train.py` makes the model and LightGBM's own answers; do not edit those by hand.
- [`DESIGN.md`](DESIGN.md): why it is built like this.

It is a package of its own, with its own `package.lock`, so sfandrei does not depend on anything here.
