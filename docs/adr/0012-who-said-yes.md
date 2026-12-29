# 0012: Who said yes

**Problem.** All operators shared one login, so nobody could say later who approved an order, or who said that a battery had not heard one.

**Decision.** Every person has an account at the control room's NATS server, and an answer ends with their name: `andrei.north.approval.ana`.

- **The server checks the name, not we.** Each account may publish only under its own name, so ben cannot sign as ana. `desk` needs no list of people, no key and no password.
- **`desk` takes the name from the subject** and writes it into the message for `act`. A name in the payload is thrown away, because nobody has checked it.
- **The name is on disk in the same record as the answer.** So there is no yes whose name was lost, also if `act` dies right after it. The first answer counts, and with it its name.
- **`ask` and `panel` take the name from `NATS_URL`.** An address like `tls://TOKEN@host` has no name, and its token is never put into a subject.
- **`tools/operators.sh ana ben`** prints `tools/nats.conf` with an account for each.
- **A verdict and a restart are signed as well**, but the name is only in the log of `act` or `desk`. A verdict ends a doubt in strigoi's journal, and there is no room for a name in that.

**What is left.**

- **Whoever has the login is that person.** Whoever has the link to somebody's page answers as them, too.
- **An answer without a name still counts** if the server lets it through, as one without accounts does. The rules in `tools/nats.conf` do not.
- **Over MQTT the name is only what the message says.** With the rules in `tools/mosquitto.acl` only sfandrei can send an answer there.
- **0.4 cannot read a signed answer.** It calls such a run stuck, and tells no battery. An answer without a name is on disk as before.
- The journal keeps an ended run for a day, and the desk's book for a month. Neither is proof against somebody who can write to the disk or to the server.

**Checked by** `desk_tests.blood`, `act_tests.blood`, `room_tests.blood`, and `tools/night.sh`, where ana says yes and `act` dies right after it, ben says no, and ben tries to sign as ana.
