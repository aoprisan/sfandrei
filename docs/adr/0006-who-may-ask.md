# 0006: Who may ask, and who may decide

**Problem.** Whoever reached either server could approve an order to a battery, or give one, and listen to everything.

**Decision.**

- **TLS to both servers, and each proves its name.** We trust the authorities of this machine, or only those in `NATS_CA` and `MQTT_CA`. There is no way to skip that.
- **No password without TLS**, except to a server on this machine. The program refuses to start instead.
- **The NATS address, which holds the password, is in the environment**, not in the arguments, which everybody on a machine can read. It is never printed.
- **The servers decide who may do what.** With the accounts in `tools/nats.conf` only `desk` hears requests and answers them, `operator` may approve, `viewer` may only ask. `desk` cannot tell who asked. Checking that there as well would need a second list of people.
- **Over MQTT only sfandrei can approve and order**, by the rules in `tools/mosquitto.acl`. Each site has an account that speaks for that site alone.
- **One MQTT account for all sons.** They have the same user and the environment of their father, so three passwords would protect nothing.
- **Only the servers we were told.** `desk` does not follow a server's hints to others.
- **The certificates are checked before the father starts his sons.** If the file is missing later, a son waits for it, because dying again and again would take the others along.

**What is left.**

- **Mosquitto does not tell when it forbids something.** It says yes to the sender and drops the message. If the rules forbid the order itself, `act` takes it for sent, hears nothing from the battery, and writes down that nothing was delivered. So try the rules after every change.
- A site's account can take the client id of a son and so throw it off the server, again and again. It can approve nothing that way, but it can keep us from working.
- A site can lie about itself: its load, and what its battery did.
- TLS is Blood's own and unaudited.
- Two operators share one account, so nobody can say later which one said yes.

**Checked by** `room_tests.blood`, `tools/night.sh`, which uses both sample configurations and tries what each account must not do, and `tools/storm.py`, where everything of sfandrei goes over TLS.
