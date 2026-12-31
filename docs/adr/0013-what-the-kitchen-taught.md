# 0013: What the kitchen taught

**Problem.** usturoi was a second application on the same eight libraries: a kitchen that cooked for several delivery apps, and timed every dish so that an order was ready all at once. It had answered its questions, and it cost time at every step: 158 of 523 seconds of a CI run, and 3 of the 5 runs that ever failed. All three look like faults of its trial scripts and not of the kitchen.

**Decision.** usturoi is retired after 0.15.0, and what it found is kept here.

- **The code is at the tag `v0.15.0`**, in [`usturoi/`](https://github.com/aoprisan/sfandrei/tree/v0.15.0/usturoi). It is a package of its own with pinned versions, so it builds from there. Its README says what each file is, what held and what was missing.
- **The libraries do not need it as a test.** Sparkplug, strigoi's `Heart`, child runs and offered answers, kvisl's hopping windows, LightGBM with categories and pricolici's Gradient all have tests in the libraries themselves.
- **What it taught was in its README and not only in the program**, so it can be kept without the code. That is the rest of this page.
- **Its page in `operator/` went with it.** The admin pages are for the plant and the game now.
- 18 commits had touched it since its last feature, and in its Blood code they changed the versions and two lines. Every new Blood and every library release had to be tried in three applications instead of two. What it still lacked, such as keys for the apps at the door, is work that taram needs more.

Everything in it was pretend: the stations were a program, and the training data was made up.

## The trials

They came first, each with one question about something that sfandrei does not use. The stove was a file there.

| Trial | Question | Answer |
|---|---|---|
| `dish` (strigoi) | Can one process hold many orders, each asleep until its next dish? | Yes. 40 at once, each dish at most 5 ms late. 20 orders killed while 20 steaks were in doubt: nothing was cooked twice. |
| `orders` (vircolac, strigoi) | Do several workers share one stream, and does another go on when one dies or hangs? | Yes. 60 orders, each sent twice, one worker killed and one frozen: each was cooked once. |
| `grill` (skeyti) | Does the kitchen notice a dead grill, and know whether it took a job? | Yes, a killed one at once. A frozen one should take one and a half times the keep-alive, which was never tried. |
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
8. **A limit that follows latency was no better here.** The kitchen served 8 at a time. Both limits let through as many orders, but with a fixed limit of 16 half were done within 40 ms, and with Gradient, which went up to 25, within 60 ms. One run each, so it proves little. A fixed limit comes first, and Gradient only if it wins a fair comparison.

**The door was built in another way than in the trial**, too. A place was taken for as long as an order was in the house, not for one HTTP request, so the door used pricolici's core and not its HTTP adapter's limiter. The limit was fixed, and nothing was learnt from how long an order takes: that says what was ordered, not how busy the kitchen is. kvisl counted what happened at the door in windows of 10 seconds, but it did not merge the apps: `kvisl.merge` waits for the one whose turn it is, so a quiet app would hold up the others.

**The actors came last.** A lock would do for giving away burners, too. What leikari added: a question has a deadline, a chef that is stuck is found and named, and one whose station was switched off and on starts over with an empty table. That loses nothing, because what cooks is in the station's own reports. No chef had a reason to crash, so restarts after a crash were not used.

**Point 2 was built in another way**: the kitchen neither slept nor waited for an omen. An order went on in turns, and a recorded step looked for the next one: a dish to start, one that is done, or an answer. An answer came from the page of the same process, so it needed no omen.

## Does planning for full stations help?

The plan knew that a station was full: each dish heard from its chef when there should be a burner for it, and the others started later for its sake. `tools/cold.py` sent the same rush to two programs, one before that and one with it: 36 orders of 2 to 4 dishes, as fast as the door let them in. Six rushes for each, which were not looked at while the rules were written. Minutes of the kitchen, on a shared machine with 4 cores:

| | before | with planning |
|---|---:|---:|
| A dish stands until its order is complete, mean | 2.9 | 1.7 |
| the worst one | 69 | 63 |
| The order is ready that far from the first plan, mean | 17 | 8 |
| An order takes, mean | 34 | 34 |

Orders do not get faster, because the burners are the limit. Two rules were changed on the way, on three other rushes. The line goes by the age of the order, because a dish that gives way to a slower one lost its place. And an order whose time has come starts its slowest dish on the first burner it can get, because it could otherwise wait very long for two at once.

**What is left.**

- **There is no example of Sparkplug in an application any more.** That is the one real loss. If somebody misses it, the plant's batteries are a better home for it than a kitchen.
- There is also no example left of many long runs in one process, or of workers that share a stream. The trials above say that both work, and the tag has the programs.
- **Point 8 is one run each.** taram's gate has a fixed limit for that reason and because it is simpler, and the plant's desk still has a moving one that nobody has measured. Neither may claim more than this page does.
- All numbers here were measured once, and nothing in the repository can repeat them now. To do so, check out the tag.

**Checked by** nothing in this repository any more. At the tag: `just orders` and `just trials` in `usturoi/`, and `tools/cold.py` for the table.
