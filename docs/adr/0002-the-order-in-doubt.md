# 0002: The order in doubt

**Problem.** The battery obeys every order it hears. If `act` dies after an order went out and before that is on disk, sending again may discharge twice, and not sending may discharge never.

**Why not a retained state?** Then a repeat would do no harm, and strigoi would have nothing to do. But a battery that was offline would obey an order from hours ago when it comes back. So the order is a message of its own, at QoS 2 and not retained. What is retained is the battery's report.

**Rule.** The order is a `.Once` step. If it is in doubt:

- The battery's report with the name of the run proves that it heard the order. That settles it.
- **Silence proves nothing.** The battery may be offline with the order done. Then a person has to say, with a `verdict`.
- **A verdict is about one doubt.** "It did not happen" sends the order again, and that one can be in doubt too. The same verdict, late or twice, would then send a third. So the activation says `since` when the order is in doubt, taken from the journal, and only a verdict with the same `since` counts.
- skeyti's `NotSent` proves that the order never left. Then there is no doubt, and the step is cleared.

**One memory, not two.** skeyti could keep its session in a `FileStore`, and would then send an open order again by itself after a restart. strigoi would not know. So skeyti forgets, and the journal decides.

**The report is an answer.** "How much did the battery give?" is an omen like the operator's approval, with a deadline. The run does not care whether a person or a battery answers.

**Checked by** `act_tests.blood`, which cuts off each deed in turn and counts the orders, by `tools/night.sh` with a real kill, and by `tools/storm.py` with hundreds at random moments.
