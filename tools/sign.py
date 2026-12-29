#!/usr/bin/env python3
"""Sends one request to a subject, whatever it is, and prints the reply or what the server has against it.

    sign.py HOST:PORT USER PASSWORD CA.pem SUBJECT PAYLOAD
"""
import json, socket, ssl, sys

address, user, password, ca, subject, payload = sys.argv[1:]
host, port = address.split(":")
raw = socket.create_connection((host, int(port)), 5)
assert raw.recv(65536).startswith(b"INFO ")
line = ssl.create_default_context(cafile=ca).wrap_socket(raw, server_hostname=host)
line.settimeout(5)
hello = json.dumps({"user": user, "pass": password, "verbose": False, "pedantic": False, "headers": True, "no_responders": True, "tls_required": True})
line.sendall(f"CONNECT {hello}\r\nSUB _INBOX.sign 1\r\nPUB {subject} _INBOX.sign {len(payload.encode())}\r\n{payload}\r\n".encode())
heard = line.makefile("rb")
for head in heard:
    if head.startswith((b"-ERR", b"HMSG")):
        sys.exit(print(head.decode().strip()))
    if head.startswith(b"MSG"):
        sys.exit(print(heard.read(int(head.split()[-1])).decode()))
    if head.startswith(b"PING"):
        line.sendall(b"PONG\r\n")
