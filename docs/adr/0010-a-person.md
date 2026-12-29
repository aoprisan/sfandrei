# 0010: What no further life can mend

**Problem.** If the journal is damaged, `act` ends with an error, and the father starts it again, and again, until all go with exit code 1. That looks like any other fault, and something outside, such as systemd, starts everything once more.

**Decision.** `act` ends with exit code 3 if the journal is there but makes no sense. The father knows this code (draculea's `final_codes`), gives it no further life, stops the others, says that `act` needs a person, and ends with 3 himself.

- **Only for that.** A full disk or a missing right can pass, so they are deaths like any other.
- **Nothing is repaired or deleted.** The journal is the only one who knows which order went out. A person decides, with the battery's own records at hand.
- With systemd, `RestartPreventExitStatus=3` keeps it from trying for ever.

**Checked by** `tools/night.sh`, which scribbles over the journal at the end.
