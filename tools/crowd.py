#!/usr/bin/env python3
"""A crowd at the desk: many questions at once over one NATS connection, and behind them one request that matters.
Fails unless everybody gets a reply, somebody is sent away, and the last one is let in.

    crowd.py HOST:PORT USER PASSWORD CA.pem QUESTIONS SITE
"""
import json, socket, ssl, sys, time

address, user, password, ca, many, site = sys.argv[1:]
host, port = address.split(":")
many = int(many)
raw = socket.create_connection((host, int(port)), 5)
info = raw.recv(65536)
assert info.startswith(b"INFO ")
line = ssl.create_default_context(cafile=ca).wrap_socket(raw, server_hostname=host)
line.settimeout(5)
hello = json.dumps({"user": user, "pass": password, "verbose": False, "pedantic": False, "name": "crowd", "tls_required": True})
out = [f"CONNECT {hello}\r\nSUB _INBOX.crowd.* 1\r\n"]
out += [f"PUB andrei.{site}.ask _INBOX.crowd.{i} 0\r\n\r\n" for i in range(many)]
out.append(f"PUB andrei.{site}.restart.{user} _INBOX.crowd.{many} 0\r\n\r\n")
began = time.monotonic()
line.sendall("".join(out).encode())
got, buffer, urgent_after = {}, b"", 0
while len(got) <= many:
    buffer += line.recv(65536)
    while b"\r\n" in buffer:
        head, rest = buffer.split(b"\r\n", 1)
        word = head.split()
        if word[:1] != [b"MSG"]:
            if word[:1] == [b"-ERR"]:
                sys.exit(head.decode())
            if word[:1] == [b"PING"]:
                line.sendall(b"PONG\r\n")
            buffer = rest
            continue
        size = int(word[-1])
        if len(rest) < size + 2:
            break
        number = int(word[1].rsplit(b".", 1)[1])
        got[number], buffer = json.loads(rest[:size]), rest[size + 2:]
        if number == many:
            urgent_after = time.monotonic() - began
served = sum(got[i]["ok"] for i in range(many))
if not got[many]["ok"] or served in (0, many):
    sys.exit(f"{served} of {many} served, and the last one: {got[many]}")
print(f"{served} of {many} questions answered, {many - served} sent away at once, and the request behind them was passed on after {urgent_after * 1000:.0f} ms")
