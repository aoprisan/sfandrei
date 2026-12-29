# 0008: Who waits at the desk

**Problem.** `desk` serves one request at a time. If hundreds ask at once, an operator's yes stands at the end of the line, and whoever asked gives up after five seconds.

**Decision.** `reception.blood` puts a [pricolici](https://github.com/aoprisan/pricolici) limiter at the door.

- **A place is a permit**, and a permit is linear: a request that is let in and then forgotten does not compile.
- **Answers are critical, questions are low.** A quarter of the places is kept for answers, and answers are served first.
- **Whoever finds no place hears so at once**, with "too many are asking, so ask again in a moment". A quick no is better than none.
- **The number of places moves** between 8 and 128 and starts at 32 (AIMD). A request that took longer than two seconds counts as too much to do.
- **It gives no rights.** Who may answer is still decided by the NATS server (ADR 0006), and what an answer means by `act` (ADR 0005).
- **The mailbox in front of it holds 2,048 requests.** What does not fit there is lost without a word, so it has to be larger than any crowd that we expect.

**What we do not claim.** Nobody has measured that this limit does better here than a fixed one of 32, and with requests this short it may well not. pricolici's own advice is the same: use a fixed limit if you know what your backend can take. What counts here is the reserved quarter, the quick no and the permits.

**Checked by** `reception_tests.blood`, and by `tools/night.sh`: 300 questions arrive at once with one request behind them that is not a question, and that one has to get through.
