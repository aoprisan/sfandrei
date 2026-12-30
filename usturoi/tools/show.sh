#!/usr/bin/env bash
# The kitchen with its page and a few orders, until Ctrl-C. NATS_SERVER names the NATS server if it is not on the PATH, and
# PORT the port of the page. Nothing is kept.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d); jobs_=()
trap 'kill "${jobs_[@]}" 2>/dev/null || true; wait 2>/dev/null || true; rm -rf "$work"' EXIT
trap 'exit 0' INT TERM
blood build usturoi.main -o "$work/usturoi" >/dev/null
(cd ../operator && blood pkg fetch && blood build consoleui.main -o "$work/operator") >/dev/null
free() { python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])'; }
mqtt=127.0.0.1:$(free); port=$(free); nats=nats://127.0.0.1:$port
"$(PATH=$PATH:/usr/sbin command -v mosquitto)" -p "${mqtt#*:}" >/dev/null 2>&1 & jobs_+=($!)
"${NATS_SERVER:-nats-server}" -js -sd "$work/js" -a 127.0.0.1 -p "$port" >/dev/null 2>&1 & jobs_+=($!)
sleep 1
"$work/usturoi" stations "$mqtt" & jobs_+=($!)
"$work/usturoi" kitchen "$mqtt" "$nats" "$work/journal" & jobs_+=($!)
API_PORT="${PORT:-8090}" WEB_PORT="${WEB_PORT:-8091}" SERVICE=usturoi "$work/operator" & web=$!
jobs_+=("$web")
export DOOR=${DOOR:-$(free)}
"$work/usturoi" door "$nats" & jobs_+=($!)
sleep 1
"$work/usturoi" order "$nats" owl steak fries salad
"$work/usturoi" order "$nats" bat pizza tiramisu
sleep 2
"$work/usturoi" order "$nats" fox falafel burger hummus
echo "supper time, for a minute: tools/rush.py $DOOR 60"
echo "another one: $work/usturoi order $nats owl steak fries"
wait "$web"
