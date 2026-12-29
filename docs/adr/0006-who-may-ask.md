# 0006: Who may ask, and who may decide

**Problem.** Whoever reached the NATS server could approve an order to a battery, listen to everything, or answer in place of the desk.

**Decision.**

- **TLS, and the server proves its name.** `desk` and `ask` trust the authorities of this machine, or only those in `NATS_CA`. There is no way to skip that.
- **No password without TLS**, except to a server on this machine. The program refuses to start instead.
- **The address is in the environment**, not in the arguments, which everybody on a machine can read. It is never printed.
- **The server decides who may do what**, with the accounts in `tools/nats.conf`: only `desk` hears requests and answers them, `operator` may approve, `viewer` may only ask. `desk` cannot tell who asked. Checking that there as well would need a second list of people.
- **Only the servers we were told.** `desk` does not follow a server's hints to others.
- **The certificates are checked before the father starts his sons.** If the file is missing later, `desk` waits for it, because dying again and again would take the others along.

**What is left.**

- The MQTT server takes an approval from anybody who may publish there. Until it has accounts of its own, keep it where only sfandrei, the meters and the batteries can reach it.
- TLS is Blood's own and unaudited.
- Two operators share one account, so nobody can say later which one said yes.

**Checked by** `room_tests.blood`, `tools/night.sh` with all three accounts and a stranger, and `tools/storm.py`, which does everything over TLS.
