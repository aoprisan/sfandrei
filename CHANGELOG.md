# Changelog

## 0.21.0, 2 January 2027

**The browser game has auctions for every good and takes other game files**, and both applications use kvisl 0.3.0.

**Upgrading** needs no conversion. Besides kvisl, which writes nothing to disk, neither application has changed: the rest is the page of the game and its tools.

- **The browser game has auctions for every good**, and not only for wood. Players choose the good, how many, the lowest price and how long, see the open auctions of all goods in one list, and read why the bank refused something. Before, a button to bid was there also for who had nothing to bid with.
- **`just play` takes a game file**: `just play games/valley.json`. Goods, recipes and places come from the file, and where trading works only at a market the page shows the way.
- **The page works without quests and contests.** Before, it showed nothing new when one of them was away. It asks for what is away once a minute and not every second, because the gate takes each "closed at the moment" for too much work and then refuses other requests, too.
- **kvisl 0.3.0** in both applications, in place of 0.2.3. No code changed for it. Its new parts, such as `save` and `restore`, are not used here.

## 0.20.0, 1 January 2027

**taram's bank is nearly twice as fast when many ask at once**, and both applications are for Blood 0.0.30.

**Upgrading** needs no conversion, and the way back is open. A realm of 0.19.0 was killed with work on its way and went on with 0.20.0, then with 0.19.0 and with 0.20.0 again. What the bank had said yes to was there each time, and the news had no gap.

- **taram's bank does nearly twice as many commands**: 1,572 to 1,694 a second in place of 827 to 953, with 32 at once. Commands that wait at the same time share one flush, and each is still answered only after that. One that comes alone is as fast as before.
- **For Blood 0.0.30.** Blood 0.0.28 still works on the same journals: a bank went from one to the other and back, and an activation that waited for a person went on with the new one. With skeyti 0.3.4, kvisl 0.2.3, leikari 0.2.3, draculea 0.3.4, strigoi 0.8.1, transilvania 0.3.4, pricolici 0.2.4 and vircolac 0.16.6. They do the same as before.

## 0.19.0, 1 January 2027

**The plant forecasts how the load changes, and no longer the load itself.** On 360 real buildings the old way was worse than no model. The new one is better in 98% of them if it is trained on the building, and then makes fewer than half as many calls as the old one trained on it.

**Before you upgrade:** a `MODEL` or `MODEL_WHY` of your own has to be trained anew, for the change to the next hour, and `watch` refuses an old one. Give the old `MODEL` to `panel` as `MODEL_LOAD`. Whoever reads `SITE/forecast` has to expect `{"silent":["load"]}`, and `SITE/why` has `now` in place of `today`. Journals and vaults need nothing: a plant and a realm of 0.18.0 were killed in the middle of their work and went on with this version.

- **A model for each site.** `sfandrei record` writes the readings down, `model/learn.py` makes a model out of them, and `MODELS` names the folder. It uses trees only if they beat "as it is now" on readings that it has not seen, and says so. `record` needs an account at the MQTT server, see `tools/mosquitto.acl`. [ADR 0015](docs/adr/0015-a-model-for-each-site.md) says how many readings it takes.
- **Limits for each site.** `LIMIT_KW=400,north=650` is 650 kW for north and 400 for all others, and `BATTERY_KW` takes the same. A name that is no site is refused at the start.
- The load chart of the admin page fits sites of any size. Before, it ended at 600 kW.
- **A stream that hangs is noticed.** Until now only the actors were watched. `watch` stops its beat, says who it was, and gets another life. `andrei/SITE/haunt` takes `stall` to try it.
- **The desk lets 128 wait from the start**, and not 32. Measured against fixed limits, the moving one is worth keeping, and this is the better place to begin ([ADR 0008](docs/adr/0008-the-waiting-room.md)).
- With `MODELS`, `/whatif` stays off. `model/weather.py` tried a model of the site's own for it, and on real buildings that was mostly worse than one that knows no weather ([ADR 0011](docs/adr/0011-what-if.md)).
- **taram has auctions**: `POST /act/auction`, `POST /act/bid` and `GET /auctions/GOOD`. All of it goes to the best bid, whoever is outbid has their coins back at once, and a late bid leaves time for another. Nobody can bid with the coins that they got for coming. Contests of sellers count it as a sale. **Do not go back to an earlier version of taram afterwards**: it does not know the new letters. Programs of your own that read the news meet a new fact, `Auctioned`.
- The browser game has the auctions of wood, and says why the bank refused something. Before, it said that the gate was away.
- **Without its load meter a site has no forecast.** Before, the model guessed from the hour and the weather. So no battery is called for such a site until the meter speaks again.
- The model that comes with the program still knows only made-up data, and is still worse than no model on real buildings. [ADR 0014](docs/adr/0014-the-forecast-on-real-buildings.md) has all numbers, and `model/real.py` measures them again.

## 0.18.0, 1 January 2027

**In taram there are contests, and work that takes time can be seen and taken back.**

**Before you upgrade:** nothing has to be converted, and what a bank of 0.17.0 has in the making is still ready in time. **Do not go back to an earlier version of taram afterwards**: it does not know the new letters. With [`nats.conf`](taram/tools/nats.conf) the server needs a `CONTESTS_PASSWORD` now, also if you have no contests.

- **`taram contests`** pays who found, made or sold the most by the end of a round, as [a file](taram/games/contests.json) says. `GET /contests` shows who leads. What somebody buys counts against what they sell, so two friends who sell to each other get nowhere, and a round is only over when everything before its end was heard.
- `taram backup` copies the contests as well, and does not mind if there are none.
- **`/me` has `works`**: what is in the making, when it is ready and how long that still is.
- **`POST /act/stop`** takes one of them back before it is ready, with everything it took and the fee.
- The fee of a recipe goes to the treasury when the goods are ready, and no longer at the start. Until then the audit counts it, and what the recipe took, as the player's.
- The meadow has a kiln: 4 wood become 8 planks in an hour, where the saw makes 6 in seconds. Its page shows what is in the making.
- A check that counted the realm too early waits now, see [`realm.py`](taram/tools/realm.py).

## 0.17.0, 31 December 2026

**taram's bank is some 1.7 times as fast, and a journal opens again after a rare kind of crash**, both with strigoi 0.8.0.

**Before you upgrade:** nothing has to be converted. A realm and a plant of 0.16.0 were killed in the middle of their work and went on with this version. The realm also went back to 0.16.0.

- **taram's bank did 479 to 567 commands a second** in place of 228 to 323, with 32 at once. All letters of a command wait for the disk once, together, and the answer still goes out only after that. The goal was twice as many: the [roadmap](ROADMAP.md) says what is left.
- **A journal opens after a crash and a power cut.** If a program died just before a flush and the power failed soon after, its journal could refuse to open, in the plant as well as in taram, and somebody had to look at it.
- A new check, `tools/realm.py answered` in `taram/`: the bank is killed right after it has said yes, and what it said yes to is there.

## 0.16.0, 31 December 2026

**[taram](taram/README.md) can run for long**: its bank no longer fills the disk and can be backed up while it runs, and each of its programs has an account of its own. sfandrei gets a repair. usturoi, the kitchen, is retired.

**Before you upgrade**

- **Bring all programs of taram to this version together.** Requests have other subjects: `taram.bank.give.quests` and not `taram.bank`, see `taram/rights.blood`. A program of your own has to use the new ones, and `taram ask` finds them by itself.
- **Do not go back to an earlier version of taram afterwards.** It forgets which keys have ended.
- No folder has to be converted. A realm and a plant of 0.15.0 were killed in the middle of their work and went on with this version. Keys and budgets from before stay good.
- **A password for NATS goes only to a server on this machine**, because taram speaks without TLS. If the address has a password and another machine in it, taram does not start.

**In taram**

- **The bank's folder no longer grows without end**, with strigoi 0.7.4: 25 MB after 200,000 commands and never more than 44, where it had 5.4 GB. A folder from before shrinks while the bank works. `tools/load.py long` measures it.
- **The bank is up to half as fast again**: some 280 commands a second in place of 190, with 32 at once. The [roadmap](ROADMAP.md) says where the rest of the time goes.
- **`taram backup NATS NAME`** copies the folders of prices, quests and bank while they run, which holds up the bank for some 15 ms, whatever its size. `taram forget-news NATS` is for the way back, and the [README](taram/README.md#backup-and-the-way-back) says how.
- **`taram book NATS DAYS`** shows what came in and went out on each day, in coins and goods, and why. `taram prices` keeps this book. In a folder from before it begins with the news that the stream still has, and those say nothing of welcomes, fees and what recipes took.
- **The news says more**: a new kind of fact, `Welcomed`, and more in `Made` and `Ended`.
- **[Accounts](taram/README.md#accounts) for the programs**, in `taram/tools/nats.conf`. A merchant that somebody has broken into can spend its own budget and nothing more.
- **Merchant and quests no longer fill their own budget.** The owner does, once, with `taram grant NATS FILE`, and they wait for it.
- **Players can end a key that somebody has stolen**, with `POST /key`, and keep name and coins.
- **`just storm`**: random deaths of its programs and servers while a crowd plays, 45 seconds in CI and an hour every night.

**In sfandrei**

- **A state that the MQTT server never takes no longer holds up the others.** With a server that takes only small packets, `watch` fell silent at its first forecast, without a word. Now it says which one it cannot send, and goes on.
- **When a program cannot start, it says why**, and `panel` names the file of the page that it cannot read.
- strigoi 0.7.4 and vircolac 0.16.5, in both applications. vircolac waits before it asks a NATS server again that refuses or throws us out.

**What is gone**

- **usturoi.** Its code is at the tag `v0.15.0`, and builds from there. What its trials found is in [ADR 0013](docs/adr/0013-what-the-kitchen-taught.md).
- **The admin pages in `operator/` are for the plant only**, and `SERVICE` is no longer read. Whoever runs a kitchen of 0.15.0 needs the pages of 0.15.0 as well.

## 0.15.0, 30 December 2026

**The admin pages show the way of data through each library**, for the plant, the kitchen and the game. The three applications themselves do the same as in 0.14.0.

- **Dashboards with Dreyri** for all three, in `operator/` and `taram/web/`. `just show`, and `just play` in taram, start them.
- **"Libraries"**, a new page there: one picture for each of the eight libraries, with what goes in, what the library does with it and who gets the result. Every shape that moves was counted since the last look, and an arrow that nobody counts stands still.
- **`tools/monitor.py`** in taram counts messages by subject and topic, without reading them.

Nothing has to be converted.

## 0.14.0, 30 December 2026

**In [taram](taram/README.md) players can pay each other.** sfandrei and usturoi do the same as in 0.13.0.

- **`POST /act/pay`** with `to` and `coins`. Like every command it has an id and happens once.
- **The welcome can be spent and not given away**: a payment has to leave as many coins as somebody got for coming. So false names cannot send theirs to one player.
- **`/me`** says how much somebody `can_pay`, and the last 16 payments that they `got`. In the news a payment is `taram.news.paid`.

**What it does not close.** Coins still move with goods at a silly price or with bets, as before.

Nothing has to be converted. For wallets from before, the welcome is what the game file gives now. On the way back 0.13.0 reads the folder of this version, and forgets who paid whom last.

**How it was tested.** taram: 65 tests, and fifteen checks with real servers. In the new one 100 false names try to give their welcome away, and the crowd of the big check pays each other while everything is killed. A folder of 0.13.0 was opened with this version, then with 0.13.0, and with this one again.

## 0.13.0, 30 December 2026

**[taram](taram/README.md) remembers what goods have cost.** sfandrei and usturoi do the same as in 0.12.1.

- **`taram prices`**, a new program, follows the news of every sale and keeps bars of a minute, an hour and a day: the last 240, 336 and 366 in which a good was sold.
- **`GET /prices/GOOD/minute`**, `/hour` or `/day` gives them to a client, without a key. `just show` starts it with the rest.

Nothing has to be converted, and the bank did not change. The first start counts what the news still has, up to a week back. Without the program everything else works as before, and `/prices` says 503.

**How it was tested.** taram: 61 tests, and fourteen checks with real servers. In the new one the program is killed, loses its files and loses the stream, and every bar has to be what a script counts from the news. In the check with the crowd it dies four times with all the others.

## 0.12.1, 30 December 2026

All eight libraries move to their releases for Blood 0.0.28: skeyti 0.3.3, kvisl 0.2.2, leikari 0.2.2, transilvania 0.3.3, strigoi 0.7.2, draculea 0.3.3, pricolici 0.2.3 and vircolac 0.16.1. The applications do the same as in 0.12.0.

**How it was tested.** The unit tests of all three applications, and their checks with real servers.

## 0.12.0, 30 December 2026

All three applications move to Blood 0.0.28. They do the same as in 0.11.0, and no code had to change. The eight libraries stay at their versions for 0.0.27, which work with 0.0.28 as they are.

**Coming from 0.11.0.** Run `just setup`, which installs Blood 0.0.28, and build again.

**How it was tested.** All unit tests and all checks with real servers of the three applications ran again with 0.0.28.

## 0.11.0, 30 December 2026

**[taram](taram/README.md) tells a game's programs who is near.** sfandrei and usturoi do the same as in 0.10.0.

- **Who comes and who goes:** a new stream from the world for each place in the game file and for each thing with a `reach`, such as a dragon that moves. Tolls, traps and shops that greet no longer have to ask all the time.
- **`Near`** asks who is around a point.
- **Quests to visit** a place or a thing: `"deed": "Visit", "place": "market"`.

Nothing has to be converted. On the way back, 0.10.0 can read the map and forgets what reach a thing has. It refuses a quest file with `Visit`.

**How it was tested.** taram: 54 tests, and thirteen checks with real servers. In the new one the world is killed three times and its stream is deleted, and afterwards a listener knows exactly who is where.

## 0.10.0, 30 December 2026

**[taram](taram/README.md) has quests**, and a game needs only a file for them. sfandrei and usturoi do the same as in 0.9.0.

- **Quests out of a file:** gather, make, sell or buy so much of something, once, every day or every week, one after the other if you like. `taram quests` is a new program that follows the news and gives the rewards out of a budget. `games/quests.json` is an example, and `just show` has it.
- **`GET /quests`** tells a player how far they are.
- Everybody plays on when the quests are away. What was done meanwhile counts later.

Nothing changes for a game without quests, and no folder has to be converted.

**How it was tested.** taram: 49 tests, and twelve checks with real servers. In the one with 24 players all six programs are killed, 21 times in all, and each player's progress and rewards are what the news says.

usturoi: a trial failed now and then, when a worker was frozen just while it waited for NATS to confirm an order. The trial gave up there, and the kitchen itself never did. Now both let the order come again.

## 0.9.0, 30 December 2026

Four features for **[taram](taram/README.md)**, and the first numbers on how much it can take. sfandrei and usturoi do the same as in 0.8.0.

- **News for a game's own programs.** A stream with every fact from the bank: who joined, found, made, sold, staked or won something. Quests and characters can react without asking all the time. A fact is written in one go with the change that it tells of, so none is lost and none is made up. After a crash one may come again, with the same number.
- **Budgets.** A program gives away what is in its budget and no coin more, so a bug in it cannot empty the treasury. `Give` without a budget works as before.
- **A merchant** as a second example of a game's own program. It always buys and sells, follows the news, and nobody can earn anything by trading back and forth with it. `just show` has one.
- **Places.** A game file can say that something is made only at a sawmill, or that players trade only at the market. `games/valley.json` is a small game with both. Games without places work as before.
- **A full wager no longer comes close to killing the bank.** Each player gets one letter for all bets on a pick instead of one for each. 3000 bets take 0.2 seconds and not more than one.
- **Measured** with `just load`: 245 to 281 commands a second when the bank is busy, on 4 shared cores. The news costs a good part of that: 0.8.0 did 393 to 472.

A folder of 0.8.0 works as it is. Bring gate, bank and world to the new version together: an old gate does not ask where somebody stands. The way back does not: 0.8.0 does not know the new letters.

The entry for 0.8.0 says that the bank never forgets anything. That was wrong already then: it forgets the ids of commands after a week.

**How it was tested.** taram: 41 tests, and eleven checks with real servers. In the one with 24 players all five programs are killed, 17 times in all. After it the money adds up, the numbers of the news have no gap, and the news says the same as the wallets.

## 0.8.0, 30 December 2026

A third application on the same eight libraries: **[taram](taram/README.md)**, a backend for open-world games. sfandrei and usturoi do the same as in 0.7.0, with the same Blood 0.0.27 and the same versions of the libraries, and nothing has to change when you upgrade.

**What taram does.**

- **It is a platform and no game.** The map, the goods, the recipes and the money are in a game file, and everything else is a program that speaks NATS. Players walk, gather, make, trade and bet over HTTP, and hear the news over MQTT.
- **Value moves only inside letters** between undead actors (strigoi): wallets, markets and wagers. So coins and goods can be counted at any time, and a command that is sent again happens once.
- **A market** for each good with limit orders, and prices drawn into bars (kvisl). **Wagers** are a pool, so the house cannot lose, and without a result everybody gets the stake back.
- **The map** is a grid of regions with an actor each (leikari). Nobody is lost or doubled at a border, whatever dies.
- **Races** as the example of a game's own program, with a hint from a model for those who bet (transilvania).
- **Every program comes back** after a crash or a hang (draculea). What was gathered while the bank was away waits in a stream (vircolac). At the gate money goes before walking (pricolici).

`just show` in `taram/` starts all of it with three pretend players.

**What is open in taram.** Its README has the whole list. The most important:

- Coins are play money. There is no way to buy them or to pay them out, and it is not made for that.
- Whoever reaches the NATS server is master of the realm, and the gate has no TLS. Keep it on one machine.
- There is one bank, on one machine, and nobody measured how many players it is enough for. It never forgets anything, so its folder grows.

What was open in sfandrei and usturoi 0.7.0 and before, below, still is.

**How it was tested.** taram: 29 tests, among them random commands with all money counted after every step; and nine checks with real servers, in which 24 players go on while bank, world, gate and derby are killed 14 times, and not a coin is lost or made up. sfandrei and usturoi: no code changed, and their own checks ran again in CI.

## 0.7.0, 30 December 2026

Both applications move to Blood 0.0.27 and to the releases of the eight libraries for it. sfandrei and usturoi do the same as in 0.6.0, but come through short breaks of NATS more often.

**What is new.**

- **Blood 0.0.27** instead of 0.0.26.
- **vircolac 0.12.0** instead of 0.6.0. A question to JetStream that gets lost is asked again, so the desk's book and the door of usturoi come through short breaks more often.
- **The other seven libraries**: skeyti 0.3.2, kvisl 0.2.1, leikari 0.2.1, transilvania 0.3.2, strigoi 0.7.1, draculea 0.3.2 and pricolici 0.2.2. They do the same as before.
- **The control room's page gives up on the book after 0.7 seconds**, as before, but now it counts that itself. If a NATS server hangs, the new vircolac tries for about 4 seconds, and a yes on the page would have to wait for that.

**Coming from 0.6.0.**

- Run `just setup`, which installs Blood 0.0.27, and build again.
- The journals and the rules of the NATS server need nothing. Going back to 0.6.0 works as well: strigoi on Blood 0.0.26 and on 0.0.27 can open each other's journals.
- **If you copied a `Grant` from our `package.blood`**, it now needs `source: .Blood`. Blood 0.0.26 refuses that field.

**What is open.** Everything from 0.6.0 and before, below.

**How it was tested.** With exactly these versions. sfandrei: 65 tests, the scripted night, and a storm of 45 seconds in which no battery was told twice. usturoi: 25 tests, the 15 checks with real servers, and the trials. The journals: written with strigoi on one Blood and opened on the other, both ways, with 15 MB in them.

## 0.6.0, 30 December 2026

A second application on the same eight libraries: **[usturoi](usturoi/README.md)**, a kitchen that cooks for several delivery apps. sfandrei itself does the same as 0.5.0, needs the same Blood 0.0.26 and the same versions of the libraries, and nothing has to change when you upgrade.

**What usturoi does.**

- **Every dish of an order starts so that all of them are ready at once.** Models with categories say how long each takes (transilvania), and each order is a strigoi run in a journal of its own.
- **No dish is started twice**, even if the kitchen dies in the middle. If it cannot know whether a dish was started, it asks the station, and then a person: cook it again, it is ready, or call the order off. When a dish is late, the others wait with it.
- **It comes back by itself** after a crash or a hang, because draculea watches it.
- **A door for orders over HTTP** lets 16 orders into the house, and tells the others when to come back. pricolici keeps places for each app, so a loud one does not shut out the others. kvisl counts what happens at the door, and vircolac keeps the orders in NATS.
- **Each station has a fixed number of burners**, and a leikari actor shares them between the apps. The plan counts the wait for one.
- **A page** shows every order with its plan and what really happened. skeyti carries the orders to the stations, which are a program that pretends.

`just show` in `usturoi/` starts all of it, and says how to start a rush.

**What is open in usturoi.** It is a sample, with stations and training data that are made up. Its README has the whole list. The most important:

- NATS and MQTT run without passwords, and the door believes whoever says that it is `owl`. Keep it on one machine.
- In a rush, an order that needs two scarce burners can get one much sooner than the other, and a dish gets cold. `Ready in` was 8 minutes off on average, when a dish takes 1 to 15.
- An order that makes the kitchen hang every time ends it for all.

What was open in sfandrei 0.5.0 and before, below, still is.

**How it was tested.** usturoi: 25 tests; 15 checks with real servers, in which the kitchen, the door and the stations are killed, frozen and switched off, and no dish was started twice; the trials; six rushes of 36 orders; and the page in Chromium, light, dark and narrow. sfandrei: 65 tests, the scripted night, and a storm of 45 seconds in which no battery was told twice.

## 0.5.0, 29 December 2026

The plant knows who said yes. It still needs Blood 0.0.26, and the libraries are the same. **Read "Coming from 0.4.0" before you upgrade: the program and the rules of the NATS server have to change together.**

**What is new.**

- **Every person can have a login of their own**, and an answer carries its name. The NATS server checks it, `act` writes it into the journal together with the answer, and the pages, `ask` and the desk's book show it ([ADR 0012](docs/adr/0012-who-said-yes.md)). A verdict on a doubt and a restart are signed as well, and the name is in the log.
- **`tools/operators.sh ana ben`** prints the rules of the NATS server for ana and ben.

**Coming from 0.4.0.**

- **Take the new `tools/nats.conf`, or what `tools/operators.sh` prints, together with the program.** With the old one everybody can still ask, but the server refuses every answer that has a name.
- **Bring `ask` and `panel` up to date as well**, wherever they run. The new rules refuse the answers of 0.4.0, because those have no name.
- The journal needs nothing. **Going back is different:** 0.4.0 cannot read a signed answer. It calls that run stuck, and tells no battery.

**What is open.** Everything from 0.4.0 and before, below, but for the shared login, and:

- A name is as safe as its login. Whoever has the link to somebody's page answers as them.
- Without accounts at the NATS server, or with rules of your own that allow it, an answer without a name still counts.
- Who judged a doubt or started an actor over is only in the log, not in the journal.

**How it was tested.** 65 tests; the scripted night, where `act` dies right after ana said yes and her name is still there, and where ben tries to sign as ana; a storm of 45 seconds in which no battery was told twice; the control room and the flow in Chromium; this version with the NATS rules of 0.4.0, and `ask` of 0.4.0 with the new ones; and the journal of each version with the other.

## 0.4.0, 29 December 2026

You can watch the plant now, and ask it what if. It still needs Blood 0.0.26. **Read "Coming from 0.3.0" before you upgrade: the servers need new settings.**

**What is new.**

- **A second page, `/flow`**, draws every message on its way between the meters, the three sons, the batteries and a person, with the libraries in their places. It shows how each son is and what a run has done so far, takes answers, and lets an admin start an actor over ([ADR 0009](docs/adr/0009-the-flow.md)). It also runs [on the web](https://aoprisan.github.io/sfandrei/demo/flow.html), with a made-up plant.
- **A third page, `/whatif`**: move the temperature and the clouds, and see the next 24 hours of a site against its limit and its battery ([ADR 0011](docs/adr/0011-what-if.md)).
- **`just show`** starts a whole haunted plant with its page on your machine.
- **pricolici 0.2.1 at the desk**, the eighth library. If too many ask at once, some hear so without delay, and a quarter of the places is kept for answers ([ADR 0008](docs/adr/0008-the-waiting-room.md)).
- **A damaged journal ends the program with exit code 3** at once and leaves it as it was, instead of dying again and again ([ADR 0010](docs/adr/0010-a-person.md)).
- **More from the other seven**, at the same versions as before: transilvania explains each forecast; strigoi keeps a ledger for each battery in an actor on disk, and tells the steps of a run; vircolac keeps a book of earlier runs in JetStream; leikari starts an actor over on request; skeyti speaks MQTT 5, so `act` says when the server forbids an order; kvisl thins out the readings for the page.

**Coming from 0.3.0.**

- **The MQTT server has to speak MQTT 5.** Mosquitto does since 1.6.
- **Take the new `tools/mosquitto.acl`**: there are new topics. With the old one the plant does its work, but the flow stays empty in places, and each son says once which topics the server refuses.
- **Take the new `tools/nats.conf` and set `NATS_STORE`** to a folder for the book. With the old one the desk answers as before, without the book.
- **New files:** `model/why.json` beside `model/load.json`, and more in `ui/`.
- **`panel` needs the plant's `MODEL`, `BATTERY_KW` and `UTC_OFFSET`** for `/whatif`, if they are not the defaults.
- **Exit code 3 is for a person.** A service manager should not start the program again after it. For systemd that is `RestartPreventExitStatus=3`.
- The journal needs nothing, and 0.3.0 can open it again afterwards. Tried with small journals only.

**What is open.** Everything from 0.3.0 and before, below, and:

- `/whatif` is a question about the model and no forecast: the weather and the model's error stay the same all day.
- Nobody measured whether pricolici's moving limit beats a fixed one here.

**How it was tested.** 60 tests; the scripted night, with a crowd at the desk, a restart by an admin, a damaged journal and the new pages; the pages in Chromium; two storms of five minutes with logins on both servers: 209 orders, 107 doubts, and no battery was told twice; this version with the server settings of 0.3.0; and 0.3.0 on a small journal of this version.

## 0.3.0, 29 December 2026

For Blood 0.0.26. The program does the same as 0.2.0. **Read about the journal below before you upgrade.**

**What is new.**

- It needs Blood 0.0.26, and no longer compiles with 0.0.25.
- All seven libraries come from their releases for it: skeyti 0.3.1, kvisl 0.2.0, leikari 0.2.0, transilvania 0.3.1, strigoi 0.7.0, draculea 0.3.1 and vircolac 0.6.0. sfandrei uses nothing new from them.

**Coming from 0.2.0.**

- **A big journal is refused.** Blood's `kv` cannot read table files (`sst-*.sst`) that 0.0.25 wrote. A journal gets its first one after about 8 MB. `act` then says `Error.Corrupt`, the program ends with exit code 1, and the journal stays as it was, so 0.2.0 can go on with it.
- **How to replace such a journal:** let `act` finish what is open, stop sfandrei, wait for the next full hour, and then start with an empty folder. Within the same hour, an empty journal does not know that a run is over: `act` asks again, and with a second yes the battery is told twice.
- A journal without a table file needs nothing: what was settled stays settled, and an open question is asked again. 0.2.0 can also open it again afterwards.
- Topics, messages, logins and the page are as they were.

**How it was tested.** 44 tests; the scripted night; the page in Chromium; two storms of five minutes with logins on both servers: 191 orders, 140 doubts, and no battery was told twice; and a journal of 0.0.25 with 26 MB, which is refused and stays as it was.

**What is open.** Everything from 0.2.0 and 0.1.0, below.

## 0.2.0, 29 December 2026

The control room gets a page. It still needs Blood 0.0.25.

**What is new.**

- `sfandrei panel ADDRESS SITE...` shows the plant in the browser: the load of the last ten minutes, the forecast against the limit, how far each activation is, and buttons to approve, refuse and settle a doubt. It asks once more before it sends an answer, and it says so when it cannot see the plant.
- The page can do no more than its two accounts: it looks over MQTT and answers over NATS. It listens only on this machine and wants the key from the link that it prints ([ADR 0007](docs/adr/0007-the-page.md)).
- `sfandrei world` takes `north=430~15` for a load that goes up and down.
- vircolac 0.4.0 instead of 0.2.1, and Blood's own `http`. The other six libraries are as before.

**Coming from 0.1.0.**

- Topics, messages and the journal are as they were, and nothing changes for whoever does not use the page.
- With the sample `tools/mosquitto.acl`, the page needs the account `panel`: take the new file, and add a password with `mosquitto_passwd room/passwords panel`.
- `panel` reads its page from the folder `ui`, so keep that next to the program or name another one with `UI`.

**How it was tested.** 44 tests; the scripted night, which now approves through the page and tries it without the key; the page in Chromium, dark, light and on the width of a phone; and two storms of five minutes with logins on both servers: 218 orders, 118 doubts, and no battery was told twice. The storm does not use the page.

**What is open.**

- Everything from 0.1.0, below.
- Whoever has the link to the page can answer until it ends, and so can every program of the same user.
- The history on the page is in memory, so the chart begins again after a restart.

## 0.1.0, 29 December 2026

The first release. It needs Blood 0.0.25.

**What it does.** It forecasts the load of a few sites, asks an operator, and calls a battery before the grid connection is full, while parts of it crash, trap and hang. It needs all of skeyti 0.3.0, kvisl 0.1.0, leikari 0.1.0, transilvania 0.3.0, strigoi 0.6.0, draculea 0.3.0 and vircolac 0.2.1.

- `watch` forecasts, `act` keeps every activation in a journal on disk, and `desk` answers the control room over NATS. Their father kills and restarts them.
- An order that was cut off is not sent again. It is in doubt until the battery reports or a person decides.
- TLS and logins for both servers, with sample configurations in `tools/` that let only sfandrei approve and order.
- A [picture book](https://aoprisan.github.io/sfandrei/) of the seven libraries.

**How it was tested.** 36 tests, a scripted night, and a storm that kills, stops and cuts at random. The last four storms, 10 minutes each, had logins on both servers: 718 orders, 489 of them in doubt at some point, and no battery was told twice.

**What is open.**

- Do not control real equipment with it. Blood is pre-alpha, its TLS is unaudited, and the model has only seen made-up data.
- All operators share one login, so nobody can say later who approved.
- Nothing limits how much a meter or battery sends, and it can lie about itself.
- The formats of the messages and of the journal may change in any 0.x release.

More in the [limits](README.md#limits).
