# usturoi

A second sample application for the same eight libraries as [sfandrei](../README.md), in another world: a kitchen that cooks for several delivery apps, and times every dish so that an order is ready all at once.

The name: Romanian for "garlic", which people guard on Saint Andrew's night.

Everything is pretend: the stations are a program, and the training data is made up.

## The first orders

```sh
just show      # http://127.0.0.1:8091/ with three orders on the rail, and how to start a rush
just orders    # the same with crashes, checked by a script, in about half a minute, or a little more
```

Both need `mosquitto` and `nats-server`. `usturoi` without arguments says how to start each part by hand.

Open the [Dreyri rail](http://127.0.0.1:8091/) to watch the stations, door and tickets. To answer a lost or uncertain dish, paste the private link printed by the kitchen, inspect the station, then confirm your choice. The kitchen checks the key when you submit. The original rail with detailed timing bars remains on port 8090.

The [Admin view](http://127.0.0.1:8091/admin) shows door occupancy, kitchen life, burner use and recent ticket changes. Select a station to inspect its load. The served count includes only tickets still on the rail. Charts and events start when you open the tab and retain up to 120 observations. Changes between samples can be missed. Lost dishes require the kitchen key and confirmation.

[Libraries](http://127.0.0.1:8091/admin/flows) shows the way of an order through the eight libraries. What the door says is a count of the last ten seconds, so it is a number there and nothing moves for it.

`WEB_PORT` selects the Dreyri port and `PORT` selects the kitchen API port. The shared [operator package](../operator/) has its own lockfile and tests. For an existing kitchen, build it as described in the [root README](../README.md) and run `SERVICE=usturoi API_PORT=8090 WEB_PORT=8091 /tmp/operator`.

An app puts an order into a NATS stream. The kitchen asks the model how long each dish takes, writes a plan in which all of them end together, and starts each at its time. The page shows one ticket for each order: hatched is the plan, solid is what happened.

An app can also bring its order to the **door**, `usturoi door NATS`, which answers at once: `202` if it is in, or `503` and when to come back.

```sh
curl -i -H 'Content-Type: application/json' -d '{"id":"owl-1","app":"owl","dishes":["steak","fries"]}' http://127.0.0.1:8091/order
```

What holds, and is checked by `tools/orders.py`:

- Every dish of an order starts so that it ends together with the slowest one, and the order is served when the last one is done.
- **The plan knows that a station is full.** Each dish hears from its chef when there should be a burner for it, and the others start later for its sake. `Ready in` counts that wait.
- When a dish is late, those that did not start yet move with it. While one is lost, they are held back.
- **No dish is started twice.** The kitchen is killed again and again in the middle of the orders, and goes on with them at once when it is back.
- **draculea starts the kitchen again when it crashes or hangs.** A hang is found after 5 seconds, or after about 10 if it is a single order or the page that hangs while the rest works.
- If the kitchen died while it was starting a dish, it asks the station, which knows its jobs by name. A station that was off meanwhile has forgotten, so that dish stays in doubt until a person answers.
- **A person answers for a dish that is lost or in doubt**, on the page: cook it again, it is ready, or call the order off. Another try is another job, so the station does not take it for a repeat. A button pressed twice counts once, and an answer to an old question is refused.
- **The door lets 16 orders into the house, and a loud app does not take the places of the others.** pricolici keeps 3 for each of `owl`, `bat` and `fox`, and 1 for orders that did not come through the door. Whoever comes first gets the other 6.
- **No station gets more dishes than it has burners, and a free burner goes to the app that has the fewest there.** So orders of a quiet app do not wait behind all those of a loud one. One leikari actor for each station gives the burners away.
- Who was let in gets the food, and who was turned away does not. A door that is started again finds the house as full as it was, because an order has its place for as long as the NATS stream has the order.
- Orders come in while the kitchen is started again. The door is a process of its own, and draculea watches it, too.
- An order with a dish that is not on the menu is refused, and an order that comes twice is cooked once.

What is missing:

- An order that makes the kitchen hang in every life ends it for all: after 6 lives within a minute the father gives up.
- A dish that is done cannot wait for one that is cooked again, so it gets cold.
- An order can only be called off while one of its dishes is lost or in doubt. Its other dishes go on at their stations, and somebody has to throw them away.
- When burners are scarce, an order that needs two of them can still get one much sooner than the other. Then a dish stands: for up to an hour of the kitchen in the worst case below.
- A chef foresees only the orders that are in the house. Those that come later may go first, if their app has fewer dishes at the station. So a plan can be off, by 8 minutes on average in a rush.
- The door does not know who is calling: any program on this machine can say that it is `owl`. A website cannot. For real apps it needs a key for each.
- All who are turned away hear the same time to come back: how long until the next place, if orders go on leaving as in the last 10 seconds. With many of them, most will come back too early.
- `usturoi order` goes around the door, so more than 16 orders can be in the house.
- NATS and MQTT run without passwords here, so keep them on this machine.

## The trials

They came first, each with one question about something that sfandrei does not use. The stove is a file there. `just trials` runs all of them in half a minute. It needs `mosquitto` and `nats-server`.

| Trial | Question | Answer |
|---|---|---|
| `dish` (strigoi) | Can one process hold many orders, each asleep until its next dish? | Yes. 40 at once, each dish at most 5 ms late. 20 orders killed while 20 steaks were in doubt: nothing was cooked twice. |
| `orders` (vircolac, strigoi) | Do several workers share one stream, and does another go on when one dies or hangs? | Yes. 60 orders, each sent twice, one worker killed and one frozen: each was cooked once. |
| `grill` (skeyti) | Does the kitchen notice a dead grill, and know whether it took a job? | Yes, a killed one at once. A frozen one should take one and a half times the keep-alive, which is not tried yet. |
| `guess` (transilvania) | Do LightGBM's models with categories give the same here? | Yes. Times are equal to the last bit, chances to 4e-15. |
| `door` (pricolici) | Does the front door refuse with 503 when the kitchen is full? | Yes, 99 in 100 refusals took at most 2 ms, and each says when to come back. |

Measured once, on a shared machine with 4 cores. The numbers are there to see that it works, not to compare.

## What they changed in the plan

1. **An order has one place to wait, not one for each dish.** Children of a strigoi run go one after the other. When every dish slept in its own child, a steak that started later held up the fries, and nobody could call off an order through a dish that was not asked about yet. So a run waits for whichever dish comes next, and a child holds only the work on it.
2. **The wait is `omen_until`, not `sleep_until`.** Nothing can wake a sleep, but the start of a dish changes when the grill dies. An omen takes an answer from outside, within a second, and goes on by itself when the time has come.
3. **An answer to a wait that is not open is lost, and nobody is told.** That keeps an old answer from doing harm. But whoever answers has to know which wait is open, and look whether the answer took effect.
4. **Every order needs a journal folder of its own**, and all workers have to reach it: strigoi opens a journal for one process only. So the workers run on one machine. An order whose worker is frozen is locked until that worker wakes or dies, which is right, because it may still light the stove. Somebody has to kill it: draculea.
5. **An order takes longer than a stream waits.** The worker has to say `working` from its loop until the order is served, or the stream gives it to somebody else.
6. **A grill has to report its job back.** Sparkplug sends commands with QoS 0, so one can get lost. The report also settles a doubt without a person, but only if it names the job.
7. **A dish that the model does not know gets a guess anyway:** 65 seconds for dish 99. LightGBM says the same, so it is no fault of transilvania. The kitchen has to refuse such a dish itself.
8. **A limit that follows latency was no better here.** The kitchen serves 8 at a time. Both limits let through as many orders, but with a fixed limit of 16 half were done within 40 ms, and with Gradient, which went up to 25, within 60 ms. One run each, so it proves little. A fixed limit comes first, and Gradient only if it wins a fair comparison.

The door was built in another way than in the trial, too. A place is taken for as long as an order is in the house, not for one HTTP request, so the door uses pricolici's core and not its HTTP adapter's limiter. The limit is fixed, and nothing is learnt from how long an order takes: that says what was ordered, not how busy the kitchen is. kvisl counts what happens at the door in windows of 10 seconds, but it does not merge the apps: `kvisl.merge` waits for the one whose turn it is, so a quiet app would hold up the others.

The actors came last. A lock would do for giving away burners, too. What leikari adds: a question has a deadline, a chef that is stuck is found and named, and one whose station was switched off and on starts over with an empty table. That loses nothing, because what cooks is in the station's own reports. No chef has a reason to crash today, so restarts after a crash are not used.

Point 2 was built in another way: the kitchen neither sleeps nor waits for an omen. An order goes on in turns, and a recorded step looks for the next one: a dish to start, one that is done, or an answer. An answer comes from the page of the same process, so it needs no omen.

## Does planning for full stations help?

`tools/cold.py` sends the same rush to two programs: 36 orders of 2 to 4 dishes, as fast as the door lets them in. Six rushes for each, which were not looked at while the rules were written. Minutes of the kitchen, on a shared machine with 4 cores:

| | before | with planning |
|---|---:|---:|
| A dish stands until its order is complete, mean | 2.9 | 1.7 |
| the worst one | 69 | 63 |
| The order is ready that far from the first plan, mean | 17 | 8 |
| An order takes, mean | 34 | 34 |

Orders do not get faster, because the burners are the limit. Two rules were changed on the way, on three other rushes. The line goes by the age of the order, because a dish that gives way to a slower one lost its place. And an order whose time has come starts its slowest dish on the first burner it can get, because it could otherwise wait very long for two at once.

## Files

- `menu.blood`, `order.blood`, `board.blood`: the menu, the plan of an order, and what the kitchen knows. Pure, tested in `order_tests.blood`.
- `turn.blood`: what an order does next. Pure, too.
- `door.blood`: orders over HTTP. `book.blood`: who has a place in the house, and `pace.blood`: the last 10 seconds. Those two are pure.
- `chefs.blood`: an actor for each station, and `burners.blood`: who gets the next burner. The second is pure.
- `father.blood`: starts the kitchen or the door, and again. `pulse.blood`: who of its loops still works, asked before every beat. Pure.
- `cook.blood`: one order as a strigoi run. Starting a dish is the only `.Once` step.
- `kitchen.blood`: orders from the stream, the Sparkplug host, the page. `stations.blood`: the pretend stations.
- `ui/`: the page, served on 127.0.0.1 only. Anybody on the machine may look. Answers want the key in the link that the kitchen prints; it is kept in `page.key` in the journal's folder, readable by its owner only.
- `tools/orders.py`: orders from the app to the page, with crashes. `tools/cold.py`: how long dishes stand, for one program or several. `tools/rush.py`: three apps at supper time, one far too loud. `tools/show.sh`: the kitchen, to look at.
- `trials/`: a program for each trial. `tools/trials.py` runs them, kills and freezes them, and checks the stove.
- `model/`: `train.py` makes the models and LightGBM's own answers. Do not edit those by hand.

It is a package of its own, with its own `package.lock`, so sfandrei does not depend on anything here.
