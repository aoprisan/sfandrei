#!/bin/sh
# One night with everything that can go wrong, against a Mosquitto of our own on 127.0.0.1. It is the demo and
# the test: it stops with an error as soon as something is not as it should be.
# Needs mosquitto and its clients. QUIET=1 shows only the headings.
set -eu
cd "$(dirname "$0")/.."
port=${PORT:-18984}
work=$(mktemp -d)
broker="" app="" world="" ear="" show=""
stop() {
    for p in $app; do kill "$p" 2>/dev/null || :; wait "$p" 2>/dev/null || :; done
    for p in $world $ear $show $broker; do kill "$p" 2>/dev/null || :; done
    rm -rf "$work"
}
trap stop EXIT
trap 'exit 1' INT TERM

fail() { echo "night: FAILED: $*" >&2; [ -z "${QUIET:-}" ] || cat "$work/log" >&2; tail -n 30 "$work/seen" >&2; exit 1; }
title() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
note() { printf '   \033[2m%s\033[0m\n' "$*"; }
# How often file $1 has the text $2.
count() { grep -cF -- "$2" "$1" 2>/dev/null || :; }
# Waits up to 20 seconds until $1 has the text $2 at least $3 times.
until_in() { n=0; until [ "$(count "$1" "$2")" -ge "${3:-1}" ]; do n=$((n + 1)); [ $n -lt 400 ] || fail "no '$2' (${3:-1}) in $(basename "$1")"; sleep 0.05; done; }
say() { mosquitto_pub -h 127.0.0.1 -p "$port" -q 1 "$@"; }
kept() { mosquitto_sub -h 127.0.0.1 -p "$port" -t "$1" -C 1 -W 5; }
start_broker() { mosquitto -c "$work/conf" >> "$work/broker" 2>&1 & broker=$!; n=0; until say -t ready -m 1 2>/dev/null; do n=$((n + 1)); [ $n -lt 100 ] || fail "no broker"; sleep 0.05; done; }
start_ear() { mosquitto_sub -h 127.0.0.1 -p "$port" -t 'andrei/+/+' -t andrei/watch -t andrei/act -v >> "$work/seen" & ear=$!; }
lives() { count "$work/log" "draculea: $1, life"; }

printf 'listener %s 127.0.0.1\nallow_anonymous true\npersistence false\n' "$port" > "$work/conf"
: > "$work/log"; : > "$work/seen"; : > "$work/world"
# A run belongs to an hour. One that ends in the middle of this script would confuse only the script.
[ "$(date +%M)" != 59 ] || { echo "night: waiting for the full hour"; sleep $((61 - $(date +%S | sed 's/^0//'))); }
blood build sfandrei.main -o "$work/sfandrei" > /dev/null || fail "build"
[ -n "${QUIET:-}" ] || { tail --pid=$$ -f "$work/log" "$work/world" 2>/dev/null | grep --line-buffered -v -e '^==>' -e '^$' -e ' #[0-9]' -e '^backtrace' | sed -u 's/^/   /' & show=$!; }
start_broker
start_ear

title "The meters speak, and the forecast crosses the limit"
export HAUNTED=1 HOUR=12 WINDOW_MS=400 PATIENCE_MS=2500 SILENCE_MS=2000 LIMIT_KW=400
"$work/sfandrei" world "127.0.0.1:$port" north=430 south=440 east=300 2> "$work/world" & world=$!
"$work/sfandrei" "127.0.0.1:$port" "$work/journal" north south east 2> "$work/log" & app=$!
until_in "$work/seen" 'andrei/north/activation {"run":"north-' 
until_in "$work/log" 'act: north-'
until_in "$work/log" 'act: south-'
run=$(sed -n 's/.*act: \(north-[0-9]*\): asking.*/\1/p' "$work/log" | head -n 1)
other=$(sed -n 's/.*act: \(south-[0-9]*\): asking.*/\1/p' "$work/log" | head -n 1)
[ -n "$run" ] && [ -n "$other" ] || fail "nobody was asked"
kept andrei/east/need | grep -q '"kw":0' || fail "east needs no battery"
note "transilvania: $(kept andrei/north/forecast)"
note "strigoi has the question on disk: $(kept andrei/north/activation)"

title "Ghost 1: an actor crashes. leikari starts it over, and nobody else notices"
say -t andrei/north/haunt -m crash
until_in "$work/log" "leikari: the actor of north crashed"
[ "$(lives watch)" = 1 ] || fail "the process should have lived on"

title "Ghost 2: a trap ends the whole process. leikari dies with it, draculea does not"
say -t andrei/north/haunt -m trap
until_in "$work/log" "watch, life 1 is over: Death.Code { code: 101 }"
until_in "$work/log" "watch: connected" 2

title "Ghost 3: an actor hangs. leikari sees it but cannot end it, so the beats stop and draculea kills"
say -t andrei/south/haunt -m hang
until_in "$work/log" "watch, life 2 is over: Death.Silent"
until_in "$work/log" "watch: connected" 3
[ "$(grep -c "draculea: act, life" "$work/log")" = 1 ] || fail "act should not have noticed any of this"

title "Yes for north. The order goes out, and act hangs before it can write that down"
say -t andrei/north/approval -m "{\"run\":\"$run\",\"yes\":true}"
until_in "$work/world" "battery north: order 1"
until_in "$work/log" "act, life 1 is over: Death.Silent"
until_in "$work/log" "strigoi: $run rises again"
until_in "$work/log" "act: $run: settled"
note "the battery's own report settled the doubt: $(kept andrei/north/battery)"
[ "$(count "$work/world" "battery north")" = 1 ] || fail "the battery was told twice"

title "No for south: what was reserved is given back"
say -t andrei/south/approval -m "{\"run\":\"$other\",\"yes\":false}"
until_in "$work/log" "act: $other: called off"
until_in "$work/seen" "andrei/south/reservation {\"run\":\"$other\",\"kw\":$(kept andrei/south/activation | sed 's/.*"kw":\([0-9]*\).*/\1/'),\"state\":\"released\"}"
[ "$(count "$work/world" "battery south")" = 0 ] || fail "the battery of south was told"

title "The broker loses everything. The outboxes tell it again"
kill "$ear"; wait "$ear" 2>/dev/null || :
kill -KILL "$broker"; wait "$broker" 2>/dev/null || :
until_in "$work/log" "act: disconnected"
start_broker
: > "$work/seen"
start_ear
until_in "$work/seen" "andrei/act online"
until_in "$work/seen" "andrei/north/activation {\"run\":\"$run\""
until_in "$work/seen" "andrei/north/need {\"run\":\"$run\""
sleep 1
[ "$(count "$work/world" "battery north")" = 1 ] || fail "an old need started the run again"

title "The meters go silent. The model goes on with less, and its band gets wider"
kill "$world"; wait "$world" 2>/dev/null || :; world=""
until_in "$work/seen" '"silent":["load","temperature","cloud"]'
note "transilvania: $(kept andrei/east/forecast)"

title "Morning"
kill -TERM "$app"; code=0; wait "$app" || code=$?; app=""
[ $code = 0 ] || fail "exit code $code"
[ "$(kept andrei/watch)" = offline ] && [ "$(kept andrei/act)" = offline ] || fail "no goodbye"
sleep 0.2
printf '\nnight: ok. Three ghosts, one order in doubt, and the battery was told once.\n'
