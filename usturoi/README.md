# usturoi

A second sample application for the same eight libraries as [sfandrei](../README.md), in another world: a kitchen that cooks for several delivery apps, and times every dish so that an order is ready all at once.

The name: Romanian for "garlic", which people guard on Saint Andrew's night.

**There is no kitchen yet.** This folder holds small trials of what the kitchen needs and sfandrei does not use. Everything is pretend: the stove is a file, the grill a program, the training data made up.

## The trials

`just trials` runs all of them in half a minute. It needs `mosquitto` and `nats-server`.

| Trial | Question | Answer |
|---|---|---|
| `dish` (strigoi) | Can one process hold many orders, each asleep until its next dish? | Yes. 40 at once, each dish at most 5 ms late. 20 orders killed while 20 steaks were in doubt: nothing was cooked twice. |
| `orders` (vircolac, strigoi) | Do several workers share one stream, and does another go on when one dies or hangs? | Yes. 60 orders, each sent twice, one worker killed and one frozen: each was cooked once. |
| `grill` (skeyti) | Does the kitchen notice a dead grill, and know whether it took a job? | Yes, a killed one at once. A frozen one should take one and a half times the keep-alive, which is not tried yet. |
| `guess` (transilvania) | Do LightGBM's models with categories give the same here? | Yes. Times are equal to the last bit, chances to 4e-15. |
| `door` (pricolici) | Does the front door refuse with 503 when the kitchen is full? | Yes, 99 in 100 refusals took at most 2 ms, and each says when to come back. |

Measured once, on a shared machine with 4 cores. The numbers are there to see that it works, not to compare.

## What they change in the plan

1. **An order has one place to wait, not one for each dish.** Children of a strigoi run go one after the other. When every dish slept in its own child, a steak that started later held up the fries, and nobody could call off an order through a dish that was not asked about yet. So a run waits for whichever dish comes next, and a child holds only the work on it.
2. **The wait is `omen_until`, not `sleep_until`.** Nothing can wake a sleep, but the start of a dish changes when the grill dies. An omen takes an answer from outside, within a second, and goes on by itself when the time has come.
3. **An answer to a wait that is not open is lost, and nobody is told.** That keeps an old answer from doing harm. But whoever answers has to know which wait is open, and look whether the answer took effect.
4. **Every order needs a journal folder of its own**, and all workers have to reach it: strigoi opens a journal for one process only. So the workers run on one machine. An order whose worker is frozen is locked until that worker wakes or dies, which is right, because it may still light the stove. Somebody has to kill it: draculea.
5. **An order takes longer than a stream waits.** The worker has to say `working` from its loop until the order is served, or the stream gives it to somebody else.
6. **A grill has to report its job back.** Sparkplug sends commands with QoS 0, so one can get lost. The report also settles a doubt without a person, but only if it names the job.
7. **A dish that the model does not know gets a guess anyway:** 65 seconds for dish 99. LightGBM says the same, so it is no fault of transilvania. The kitchen has to refuse such a dish itself.
8. **A limit that follows latency was no better here.** The kitchen serves 8 at a time. Both limits let through as many orders, but with a fixed limit of 16 half were done within 40 ms, and with Gradient, which went up to 25, within 60 ms. One run each, so it proves little. A fixed limit comes first, and Gradient only if it wins a fair comparison.

## Files

- `trials/`: a program for each trial. `tools/trials.py` runs them, kills and freezes them, and checks the stove.
- `model/`: `train.py` makes the models and LightGBM's own answers. Do not edit those by hand.

It is a package of its own, with its own `package.lock`, so sfandrei does not depend on anything here.
