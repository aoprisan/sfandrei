# usturoi

A second sample application for the same eight libraries as [sfandrei](../README.md), in another world: a kitchen that cooks for several delivery apps, and times every dish so that an order is ready all at once.

The name: Romanian for "garlic", which people guard on Saint Andrew's night.

Everything is pretend: the stations are a program, and the training data is made up.

## The first orders

```sh
just show      # http://127.0.0.1:8090/ with three orders on the rail
just orders    # the same with crashes, checked by a script, in about 20 seconds
```

Both need `mosquitto` and `nats-server`. `usturoi` without arguments says how to start each part by hand.

An app puts an order into a NATS stream. The kitchen asks the model how long each dish takes, writes a plan in which all of them end together, and starts each at its time. The page shows one ticket for each order: hatched is the plan, solid is what happened.

What holds, and is checked by `tools/orders.py`:

- Every dish of an order starts at its time, and the order is served when the last one is done.
- **No dish is started twice.** The kitchen is killed again and again in the middle of the orders, and goes on with them at once when it is back.
- If the kitchen died while it was starting a dish, it asks the station, which knows its jobs by name. A station that was off meanwhile has forgotten, so that dish stays in doubt for a person.
- An order with a dish that is not on the menu is refused, and an order that comes twice is cooked once.

What is missing:

- **An order whose dish was lost or is in doubt waits for ever.** The page says so, but nobody can answer yet.
- The plan does not change when a dish starts late. The other dishes keep their time.
- The kitchen takes 8 orders at once, and nothing restarts it.
- NATS and MQTT run without passwords here, so keep them on this machine.
- leikari, kvisl, draculea and pricolici have no job in the kitchen yet. pricolici is in a trial.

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

Point 2 is not built: the kitchen still uses `sleep_until`, because no start changes yet.

## Files

- `menu.blood`, `order.blood`, `board.blood`: the menu, the plan of an order, and what the kitchen knows. Pure, tested in `order_tests.blood`.
- `cook.blood`: one order as a strigoi run. Starting a dish is the only `.Once` step.
- `kitchen.blood`: orders from the stream, the Sparkplug host, the page. `stations.blood`: the pretend stations.
- `ui/`: the page. It can only look, and is served on 127.0.0.1 only.
- `tools/orders.py`: orders from the app to the page, with crashes. `tools/show.sh`: the kitchen, to look at.
- `trials/`: a program for each trial. `tools/trials.py` runs them, kills and freezes them, and checks the stove.
- `model/`: `train.py` makes the models and LightGBM's own answers. Do not edit those by hand.

It is a package of its own, with its own `package.lock`, so sfandrei does not depend on anything here.
