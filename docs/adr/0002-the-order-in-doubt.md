# 0002: The order in doubt

**Problem.** The battery obeys every order it hears. If `act` dies after an order went out and before that is on disk, sending again may discharge twice, and not sending may discharge never.

**Why not a retained state?** Then a repeat would do no harm, and strigoi would have nothing to do. But a battery that was offline would obey an order from hours ago when it comes back. So the order is a message of its own, at QoS 2 and not retained. What is retained is the battery's report.

**Rule.** The order is a `.Once` step. If it is in doubt:

- The battery's report with the name of the run proves that it heard the order. That settles it.
- **Silence proves nothing.** The battery may be offline with the order done. Then a person has to say, with a `verdict`.
- skeyti's `NotSent` proves that the order never left. Then there is no doubt, and the step is cleared.

**One memory, not two.** skeyti could keep its session in a `FileStore`, and would then send an open order again by itself after a restart. strigoi would not know. So skeyti forgets, and the journal decides.

**The report is an answer.** "How much did the battery give?" is an omen like the operator's approval, with a deadline. The run does not care whether a person or a battery answers.

**Checked by** `act_tests.blood`, which cuts off each deed in turn and counts the orders, and by `tools/night.sh` with a real kill.
