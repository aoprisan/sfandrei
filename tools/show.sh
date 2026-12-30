#!/bin/sh
# The whole plant on this machine, to look at: an MQTT server, a NATS server, three sites whose load goes up and down,
# sfandrei in a haunted night, and the page. It prints the link and runs until Ctrl-C. Nothing of it is left afterwards.
# Everything listens on 127.0.0.1 only, and without passwords: this is a show and no way to run a real plant.
# Needs mosquitto and nats-server, which may be elsewhere: NATS_SERVER=/path/to/it. BINARY is one that is built already.
set -eu
cd "$(dirname "$0")/.."
port=${PORT:-18600}
nats_port=$((port + 1)) page_port=$((port + 2))
command -v mosquitto > /dev/null || { echo "show: no mosquitto" >&2; exit 1; }
command -v "${NATS_SERVER:-nats-server}" > /dev/null || { echo "show: no nats-server" >&2; exit 1; }
work=$(mktemp -d)
servers="" app="" panel="" world="" web=""
stop() {
    for p in $web $app $panel; do kill "$p" 2>/dev/null || :; wait "$p" 2>/dev/null || :; done
    for p in $world $servers; do kill "$p" 2>/dev/null || :; done
    rm -rf "$work"
}
trap stop EXIT
trap 'exit 0' INT TERM
sfandrei=${BINARY:-$work/sfandrei}
[ -n "${BINARY:-}" ] || { echo "show: building"; blood build sfandrei.main -o "$sfandrei" > /dev/null; }
(cd operator && blood pkg fetch && blood build consoleui.main -o "$work/operator") >/dev/null
printf 'listener %s 127.0.0.1\nallow_anonymous true\nset_tcp_nodelay true\nuser %s\n' "$port" "$(id -un)" > "$work/conf"
mosquitto -c "$work/conf" > "$work/broker" 2>&1 & servers=$!
"${NATS_SERVER:-nats-server}" -a 127.0.0.1 -p "$nats_port" -js -sd "$work/book" > "$work/nats" 2>&1 & servers="$servers $!"
sleep 0.5
export NATS_URL="nats://127.0.0.1:$nats_port" LIMIT_KW=400 HAUNTED=1 HOUR="${HOUR:-12}" WINDOW_MS="${WINDOW_MS:-2000}" PATIENCE_MS=8000 SILENCE_MS=3000
"$sfandrei" world "127.0.0.1:$port" north=390~22 south=418~14 east=300~25 2> "$work/world" & world=$!
"$sfandrei" "127.0.0.1:$port" "$work/journal" north south east & app=$!
PANEL_PORT="$page_port" "$sfandrei" panel "127.0.0.1:$port" north south east 2> "$work/page" & panel=$!
n=0; until grep -q 'open http' "$work/page"; do n=$((n + 1)); [ $n -lt 100 ] || { cat "$work/page" >&2; exit 1; }; sleep 0.1; done
link=$(sed -n 's/.*open //p' "$work/page")
API_PORT="$page_port" WEB_PORT="${WEB_PORT:-$((port + 3))}" SERVICE=sfandrei "$work/operator" & web=$!
echo "Paste the control room link into the Dreyri page to unlock it."
printf '\nThe control room  %s\nThe flow          %s\nCtrl-C ends it all.\n\n' "$link" "$(echo "$link" | sed 's|/#|/flow#|')"
wait "$web"
