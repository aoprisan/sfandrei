# 0008: Who waits at the desk

**Problem.** `desk` serves one request at a time. If hundreds ask at once, an operator's yes stands at the end of the line, and whoever asked gives up after five seconds.

**Decision.** `reception.blood` puts a [pricolici](https://github.com/aoprisan/pricolici) limiter at the door.

- **A place is a permit**, and a permit is linear: a request that is let in and then forgotten does not compile.
- **Answers are critical, questions are low.** A quarter of the places is kept for answers, and answers are served first.
- **Whoever finds no place hears so at once**, with "too many are asking, so ask again in a moment". A quick no is better than none.
- **The number of places moves** between 8 and 128 and starts at 128 (AIMD). A request that took longer than two seconds counts as too much to do.
- **It gives no rights.** Who may answer is still decided by the NATS server (ADR 0006), and what an answer means by `act` (ADR 0005).
- **The mailbox in front of it holds 2,048 requests.** What does not fit there is lost without a word, so it has to be larger than any crowd that we expect.

**Is the moving limit worth it?** Until 0.19.0 nobody knew. So the crowds of two minutes were played through this waiting room, with a made-up clock. "In time" is within the five seconds after which whoever asked gives up.

| | 300 questions every second: answered in time | 50 questions and 6 answers a second, and an answer takes 300 ms: late replies, and answers in time |
|---|---|---|
| fixed at 16 | 1,200 | 0 and 400 |
| fixed at 32 | 2,640 | 367 and 45 |
| fixed at 128 | 11,280 | 380 and 32 |
| moving from 32, as it was | 7,752 | 124 and 315 |
| **moving from 128** | 11,280 | 257 and 251 |

No fixed limit is good at both. A large one is right for questions, which take a moment, and wrong for answers if the MQTT server is slow: then all wait too long, and hardly anybody gets a reply in time. The moving one is never the worst, and it is not the best for slow answers: half of its replies come too late there. It used to start at 32, so the first crowd found less room than there was. Now it starts at the top.

**What that does not say.** These are crowds that we made up, and the clock, too. Six answers a second are many for 20 sites. If the MQTT server is never slow, a fixed limit of 128 does just as well. What counts more are the reserved quarter, the quick no and the permits.

**Checked by** `reception_tests.blood`, which compares the limits again, and by `tools/night.sh`: 300 questions arrive at once with one request behind them that is not a question, and that one has to get through.
