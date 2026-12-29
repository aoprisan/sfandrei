# 0006: Who may ask, and who may decide

**Problem.** Whoever reached either server could approve an order to a battery, or give one, and listen to everything.

**Decision.**

- **TLS to both servers, and each proves its name.** We trust the authorities of this machine, or only those in `NATS_CA` and `MQTT_CA`. There is no way to skip that.
- **No password without TLS**, except to a server on this machine. The program refuses to start instead.
- **The NATS address, which holds the password, is in the environment**, not in the arguments, which everybody on a machine can read. It is never printed.
- **The servers decide who may do what.** With the accounts in `tools/nats.conf` only `desk` hears requests and answers them, `operator` may approve, `viewer` may only ask. `desk` has no list of people of its own. Since [0012](0012-who-said-yes.md) an answer carries the name that the server has checked.
- **Over MQTT only sfandrei can approve and order**, by the rules in `tools/mosquitto.acl` and `tools/sites.acl`.
- **Two MQTT doors.** sfandrei has a port of its own, the meters and batteries have another, and a login for one opens nothing at the other. MQTT throws a client out when another comes with the same client id, so with one door a device could keep `act` off the server. At the door of the sites the id is the name of the account, whatever the client says.
- **Every device has an account of its own.** That follows from the ids, because two devices with one account would throw each other out. It also keeps a meter from saying what the battery did.
- **One MQTT account for all sons.** They have the same user and the environment of their father, so three passwords would protect nothing.
- **Only the servers we were told.** `desk` does not follow a server's hints to others.
- **The certificates are checked before the father starts his sons.** If the file is missing later, a son waits for it, because dying again and again would take the others along.

**What is left.**

- **Mosquitto tells only the sender that asks for a receipt.** Since sfandrei speaks MQTT 5, `act` hears that its order was forbidden, and says "forbidden" instead of waiting for a battery that never heard it. A message at QoS 0 is still dropped without a word, and so is a subscription that matches nothing you may read. So try the rules after every change.
- An account at the door of the sites must not be called like a son, such as `sfandrei-act`. It would have that client id.
- A device can lie about itself: a meter about the load, a battery about what it did.
- Nothing limits how much a device sends.
- TLS is Blood's own and unaudited.
- Two operators who share one account have one name. Give each their own ([0012](0012-who-said-yes.md)).

**Checked by** `room_tests.blood`, `tools/night.sh`, which uses both sample configurations and tries what each account must not do, and `tools/storm.py`, where everything of sfandrei goes over TLS.
