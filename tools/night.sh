#!/bin/sh
# One night with everything that can go wrong, against a Mosquitto of our own on 127.0.0.1. It is the demo and
# the test: it stops with an error as soon as something is not as it should be.
# Needs curl, openssl, python3, mosquitto, its clients and nats-server, which may be elsewhere: NATS_SERVER=/path/to/it. QUIET=1 shows only the headings.
# With xgboost (`PYTHON` names a python3 that has it) a site also gets a model of its own. LEARN=must makes that an error if it is not there.
set -eu
cd "$(dirname "$0")/.."
port=${PORT:-18984}
nats_port=$((port + 1000))
sites_port=$((port + 2000))
page=http://127.0.0.1:$((port + 3000))
room() { echo "tls://$1:$1-secret@localhost:$nats_port"; }
export NATS_STORE="" DESK_PASSWORD=desk-secret ANA_PASSWORD=ana-secret BEN_PASSWORD=ben-secret VIEWER_PASSWORD=viewer-secret
work=$(mktemp -d)
NATS_STORE="$work/book"
broker="" nats="" app="" panel="" world="" ear="" show="" pen=""
stop() {
    for p in $app $panel $pen; do kill "$p" 2>/dev/null || :; wait "$p" 2>/dev/null || :; done
    for p in $world $ear $show $nats $broker; do kill "$p" 2>/dev/null || :; done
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
# $1 comes to the door at port $2 and says something. The script itself may say anything.
say_as() { who=$1; door=$2; shift 2; mosquitto_pub -h localhost -p "$door" --cafile "$work/ca.pem" -u "$who" -P "$who-secret" -q 1 "$@"; }
say() { say_as tester "$port" "$@"; }
kept() { mosquitto_sub -h localhost -p "$port" --cafile "$work/ca.pem" -u tester -P tester-secret -t "$1" -C 1 -W 5; }
start_broker() { mosquitto -c "$work/conf" >> "$work/broker" 2>&1 & broker=$!; n=0; until say -t ready -m 1 2>/dev/null; do n=$((n + 1)); [ $n -lt 100 ] || fail "no broker"; sleep 0.05; done; }
start_nats() { "${NATS_SERVER:-nats-server}" -c "$work/nats.conf" -a 127.0.0.1 -p "$nats_port" >> "$work/nats" 2>&1 & nats=$!; }
# $1 asks or answers, and has to be told $2.
ask() { who=$1; want=$2; shift 2; got=$(NATS_URL=$(room "$who") "$work/sfandrei" ask "$@" 2>&1) || :; note "$who, ask $*: $(echo "$got" | tr '\n' ' ')"; case "$got" in *"$want"*) ;; *) fail "$who, ask $*: no '$want' but: $got";; esac; }
start_ear() { mosquitto_sub -h localhost -p "$port" --cafile "$work/ca.pem" -u tester -P tester-secret -t 'andrei/+/+' -t andrei/watch -t andrei/act -v >> "$work/seen" & ear=$!; }
# Asks the page for $1, with its key and whatever else curl is told.
get() { path=$1; shift; curl -s --noproxy '*' -H "Authorization: Bearer $key" "$@" "$page$path"; }
# The same, but only the number of the answer.
code() { get "$@" -o /dev/null -w '%{http_code}'; }
lives() { count "$work/log" "draculea: $1, life"; }

# The sample configuration, with our folder and ports, and with an account for this script.
{ sed -e "s|room/|$work/|" -e "s|tools/mosquitto.acl|$work/acl|" -e "s|tools/sites.acl|$work/sites.acl|" -e "s|8883|$port|" -e "s|8884|$sites_port|" tools/mosquitto.conf; echo "user $(id -un)"; } > "$work/conf"
{ cat tools/mosquitto.acl; printf '\nuser tester\ntopic readwrite #\nuser sfandrei\ntopic read andrei/+/haunt\n'; } > "$work/acl"
cp tools/sites.acl "$work/sites.acl"
for who in sfandrei panel recorder tester; do echo "$who:$who-secret"; done > "$work/passwords"
for who in world north-meter north-battery; do echo "$who:$who-secret"; done > "$work/sites"
chmod 600 "$work/acl" "$work/sites.acl" "$work/passwords" "$work/sites"
mosquitto_passwd -U "$work/passwords"
mosquitto_passwd -U "$work/sites"
: > "$work/log"; : > "$work/seen"; : > "$work/world"; : > "$work/nats"
command -v "${NATS_SERVER:-nats-server}" > /dev/null || fail "no nats-server"
tools/certs.sh "$work"
tools/operators.sh ana ben > "$work/nats.conf"
export NATS_CA="$work/ca.pem" NATS_CERT="$work/cert.pem" NATS_KEY="$work/key.pem"
# A run belongs to an hour. One that ends in the middle of this script would confuse only the script.
[ "$(date +%M)" != 59 ] || { echo "night: waiting for the full hour"; sleep $((61 - $(date +%S | sed 's/^0//'))); }
blood build sfandrei.main -o "$work/sfandrei" > /dev/null || fail "build"
[ -n "${QUIET:-}" ] || { tail --pid=$$ -f "$work/log" "$work/world" 2>/dev/null | grep --line-buffered -v -e '^==>' -e '^$' -e ' #[0-9]' -e '^backtrace' | sed -u 's/^/   /' & show=$!; }
start_broker
start_ear
start_nats

title "East learns from its own readings: its load goes up by 80 kW every noon"
mkdir "$work/models"
if "${PYTHON:-python3}" -c 'import xgboost' 2> /dev/null; then
    python3 tools/readings.py 35 > "$work/models/east.csv"
    said=$("${PYTHON:-python3}" model/learn.py "$work/models" east 2>&1) || fail "no model for east: $said"
    note "$said"
    [ -s "$work/models/east.json" ] && [ -s "$work/models/east.why.json" ] || fail "no model for east"
elif [ "${LEARN:-}" = must ]; then fail "no xgboost"
else note "not tried, there is no xgboost"; fi

title "The meters speak, and the forecast crosses the limit"
export HAUNTED=1 HOUR=12 WINDOW_MS=400 PATIENCE_MS=2500 SILENCE_MS=2000 LIMIT_KW=400,east=500 NATS_URL="$(room desk)"
export MQTT_CA="$work/ca.pem"
MQTT_USER=world MQTT_PASSWORD=world-secret "$work/sfandrei" world "mqtts://localhost:$sites_port" north=430 south=440 east=300 2> "$work/world" & world=$!
MODELS="$work/models" MQTT_USER=sfandrei MQTT_PASSWORD=sfandrei-secret "$work/sfandrei" "mqtts://localhost:$port" "$work/journal" north south east 2> "$work/log" & app=$!
RECORD_S=1 MQTT_USER=recorder MQTT_PASSWORD=recorder-secret "$work/sfandrei" record "mqtts://localhost:$port" "$work/readings" north south east 2> "$work/pen" & pen=$!
until_in "$work/seen" 'andrei/north/activation {"run":"north-' 
until_in "$work/log" 'act: north-'
until_in "$work/log" 'act: south-'
run=$(sed -n 's/.*act: \(north-[0-9]*\): asking.*/\1/p' "$work/log" | head -n 1)
other=$(sed -n 's/.*act: \(south-[0-9]*\): asking.*/\1/p' "$work/log" | head -n 1)
[ -n "$run" ] && [ -n "$other" ] || fail "nobody was asked"
kept andrei/east/need | grep -q '"kw":0' || fail "east needs no battery"
kept andrei/east/forecast | grep -q '"limit":500' && kept andrei/north/forecast | grep -q '"limit":400' || fail "east and north have the limits of somebody else"
note "transilvania: $(kept andrei/north/forecast)"
until_in "$work/log" "watch: north has no model in $work/models and goes by model/change.json"
if [ -s "$work/models/east.json" ]; then
    mid=$(kept andrei/east/forecast | sed 's/.*"mid":\([0-9]*\).*/\1/')
    [ "$mid" -gt 365 ] && [ "$mid" -lt 395 ] || fail "east does not go by its own model: $(kept andrei/east/forecast)"
    note "east knows its noon: $(kept andrei/east/why)"
fi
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
until_in "$work/log" "watch: no beat, because of south"

title "Ghost 4: a stream hangs. It is in no group of leikari's, but it has no pulse any more, and the rest is the same"
say -t andrei/north/haunt -m stall
until_in "$work/log" "watch: no beat, because of the averages"
until_in "$work/log" "watch, life 3 is over: Death.Silent"
until_in "$work/log" "watch: connected" 4
# The readings that piled up made every meter look silent at the end. The new life has to put that right.
n=0; until kept andrei/north/forecast | grep -q '"mid"'; do n=$((n + 1)); [ $n -lt 100 ] || fail "no forecast after the ghost: $(kept andrei/north/forecast)"; sleep 0.05; done
[ "$(grep -c "draculea: act, life" "$work/log")" = 1 ] || fail "act should not have noticed any of this"

title "The control room's page looks over MQTT, and shows itself to nobody without its key"
MQTT_USER=panel MQTT_PASSWORD=panel-secret NATS_URL=$(room ana) PANEL_PORT=${page##*:} "$work/sfandrei" panel "mqtts://localhost:$port" north south east 2> "$work/panel" & panel=$!
until_in "$work/panel" "panel: open $page/#"
key=$(sed -n 's/.*#//p' "$work/panel")
n=0; until get /api/state | grep -q '"room":"".*"stage":"asking".*"stage":"asking"'; do n=$((n + 1)); [ $n -lt 200 ] || fail "the page does not see the questions: $(get /api/state)"; sleep 0.05; done
get / | grep -q '<title>sfandrei control room' || fail "no page"
[ "$(key=wrong code /api/state)$(key=wrong code /api/answer -d x)$(code / -H 'Host: elsewhere.example')$(code /api/answer -d x)" = 401401421400 ] || fail "the page lets anybody in"
# With the page's account at the MQTT server nobody can answer.
say_as panel "$port" -t andrei/south/approval -m "{\"run\":\"$other\",\"yes\":true}"

title "The flow page gets every message once, and what the sons say about themselves"
get /flow | grep -q '<title>sfandrei flow' || fail "no flow page"
n=0; until get /api/flow | grep -q '"kind":"load".*"watch":{"lives":{"life":4,"died":"it hung".*"act":{"lives":{"life":1.*"desk":{"lives":.*"now":430.*"name":"approval","state":"awaiting"'; do n=$((n + 1)); [ $n -lt 200 ] || fail "the flow is not complete: $(get /api/flow)"; sleep 0.05; done
last=$(get /api/flow | sed 's/.*"last":\([0-9]*\).*/\1/')
get "/api/flow?after=$last" | grep -q "\"n\":$last," && fail "a message came twice"

title "What if it were colder? The panel asks the model itself, and nobody in the plant hears of it"
get /whatif | grep -q '<title>sfandrei what if' || fail "no page for other weather"
warm=$(get '/api/day?site=0&temperature=20&cloud=0' | sed 's/.*"hours":\[{[^}]*"high":\([0-9]*\).*/\1/')
cold=$(get '/api/day?site=0&temperature=-10&cloud=100' | sed 's/.*"hours":\[{[^}]*"high":\([0-9]*\).*/\1/')
[ "$cold" -gt "$warm" ] || fail "cold: $cold kW, warm: $warm kW"
note "north in the next hour: up to $warm kW at 20 degrees without a cloud, up to $cold kW at -10 under a grey sky"
[ "$(code '/api/day?site=0&temperature=99&cloud=0')$(key=wrong code '/api/day?site=0&temperature=9&cloud=0')" = 400401 ] || fail "the page answers anything"

title "An admin starts the actor of east over. leikari does it, and counts no crash"
[ "$(code /api/answer -d '{"id":"r1","site":"east","word":"restart","run":"","since":0}')" = 202 ] || fail "the page does not take the restart"
until_in "$work/log" "the actor of east starts over"
[ "$(code /api/answer -d '{"id":"r2","site":"east","word":"burn","run":"","since":0}')" = 409 ] || fail "the page takes anything"

title "Three hundred questions at once. pricolici sends most of them away, and still lets an answer in"
crowd=$(python3 tools/crowd.py "localhost:$nats_port" ana ana-secret "$work/ca.pem" 300 east) || fail "crowd: $crowd"
note "$crowd"

title "Yes for north, on the page. The order goes out, and act hangs before it can write that down"
[ "$(code /api/answer -d "{\"id\":\"n1\",\"site\":\"north\",\"word\":\"yes\",\"run\":\"$run\",\"since\":0}")" = 202 ] || fail "the page does not take the yes"
until_in "$work/world" "battery north: order 1"
until_in "$work/log" "act, life 1 is over: Death.Silent"
until_in "$work/log" "strigoi: $run rises again"
until_in "$work/log" "act: $run: settled"
[ "$(count "$work/log" "act: $run: ana says yes")" = 1 ] || fail "nobody knows who said yes"
kept andrei/north/activation | grep -q '"stage":"settled".*"by":"ana"' || fail "act died, and the name with it: $(kept andrei/north/activation)"
note "the battery's own report settled the doubt: $(kept andrei/north/battery)"
[ "$(count "$work/world" "battery north")" = 1 ] || fail "the battery was told twice"

until get /api/state | grep -q '"id":"n1","site":"north","run":"'"$run"'","since":0,"state":"ok"'; do n=$((n + 1)); [ $n -lt 400 ] || fail "the page does not say what became of the yes: $(get /api/state)"; sleep 0.05; done

title "The control room's server dies, and nobody else notices. The desk waits for it"
until_in "$work/log" "vircolac: the control room is there"
kill -KILL "$nats"; wait "$nats" 2>/dev/null || :
ask ben "Connection refused" south
start_nats
n=0; until NATS_URL=$(room ben) "$work/sfandrei" ask south > /dev/null 2>&1; do n=$((n + 1)); [ $n -lt 40 ] || fail "the desk did not come back"; sleep 0.5; done
[ "$(lives desk)" = 1 ] || fail "the desk should have lived on"

title "Whoever may only look cannot answer, and a stranger cannot even look"
ask viewer "$other: asking" south
ask viewer "Permissions Violation" south yes
ask stranger "Authorization Violation" south
[ "$(count "$work/log" "act: $other: discharging")" = 0 ] || fail "the viewer was obeyed"
grep -qF -- "-secret" "$work/log" && fail "a password in the log"

title "Over MQTT neither a device nor a stranger can say yes, or throw anybody out"
gone=$(count "$work/log" ": disconnected")
# The server says yes to the sender, and drops it.
say_as north-meter "$sites_port" -t andrei/south/approval -m "{\"run\":\"$other\",\"yes\":true}"
say_as north-battery "$sites_port" -t andrei/north/discharge -m "{\"run\":\"$other\",\"kw\":99}"
say_as north-meter "$sites_port" -t andrei/north/battery -m "{\"run\":\"$other\",\"kw\":98}"
say_as north-meter "$sites_port" -t andrei/south/load -m 9999
say_as north-meter "$sites_port" -t andrei/north/ping -m 1
say_as north-meter "$port" -t andrei/north/load -m 1 2> /dev/null && fail "a device came in at our door"
say_as sfandrei "$sites_port" -t andrei/south/approval -m x 2> /dev/null && fail "our account opens the door of the sites"
for door in "$port" "$sites_port"; do
    mosquitto_pub -h localhost -p "$door" --cafile "$work/ca.pem" -t andrei/south/approval -m x 2> /dev/null && fail "somebody without a name was let in"
    mosquitto_pub -h localhost -p "$door" --cafile "$work/ca.pem" -u sfandrei -P wrong -t andrei/south/approval -m x 2> /dev/null && fail "a wrong password was let in"
    for id in sfandrei-act sfandrei-watch sfandrei-desk; do say_as north-meter "$door" -i "$id" -t andrei/north/ping -m 1 2> /dev/null || :; done
done
# What the device may say does arrive, and it came last.
say_as north-meter "$sites_port" -t andrei/north/cloud -m 0.77
until_in "$work/seen" "andrei/north/cloud 0.77"
[ "$(count "$work/seen" "andrei/south/approval")$(count "$work/seen" "andrei/south/load 9999")$(count "$work/seen" "andrei/north/ping")$(count "$work/seen" '"kw":99}')$(count "$work/seen" '"kw":98}')" = 00000 ] || fail "a device spoke for somebody else"
sleep 0.5
[ "$(count "$work/log" "act: $other: discharging")" = 0 ] || fail "the device was obeyed"
[ "$(count "$work/log" ": disconnected")" = "$gone" ] || fail "a device threw a son out"

title "Nobody signs with the name of somebody else, or without one"
for name in .ana "" .ben.ana; do
    got=$(python3 tools/sign.py "localhost:$nats_port" ben ben-secret "$work/ca.pem" "andrei.south.approval$name" "{\"run\":\"$other\",\"yes\":true,\"by\":\"ana\"}")
    case "$got" in *"Permissions Violation"*) ;; *) fail "ben signed with '$name': $got";; esac
done
note "the server says: $got"
sleep 0.5
[ "$(count "$work/log" "act: $other: discharging")" = 0 ] || fail "a forged name was obeyed"

title "No for south, over NATS: what was reserved is given back"
ask ben "$other: asking" south
ask ben "refused: nobody asks that now" north yes
ask ben "refused: that is not in doubt now" south happened
ask ben "ok" south no
until_in "$work/log" "act: $other: ben says no"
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

title "The meters go silent. Without a load there is no forecast, and watch says so"
kill "$world"; wait "$world" 2>/dev/null || :; world=""
until_in "$work/seen" '"silent":["load","temperature","cloud"]'
[ "$(kept andrei/east/forecast)" = '{"silent":["load","temperature","cloud"]}' ] || fail "a forecast without a load: $(kept andrei/east/forecast)"
n=0; until get /api/state | grep -q '"name":"east",.*"forecast":null'; do n=$((n + 1)); [ $n -lt 100 ] || fail "the page still shows a forecast"; sleep 0.05; done

title "The desk's book has both runs, for whoever comes later"
n=0; until get /api/flow | grep -q "\"past\":\[{\"run\":\"$run\",\"kw\":[0-9]*,\"stage\":\"settled\",\"by\":\"ana\".*\"past\":\[{\"run\":\"$other\",\"kw\":0,\"stage\":\"called off\",\"by\":\"ben\""; do n=$((n + 1)); [ $n -lt 300 ] || fail "nothing in the book: $(cat "$work/panel") $(tail -n 20 "$work/nats") $(get /api/flow | sed 's/.*"depths"//')"; sleep 0.1; done
kept andrei/north/ledger | grep -q '"calls":1,"refusals":0' || fail "the ledger of north: $(kept andrei/north/ledger)"
kept andrei/south/ledger | grep -q '"calls":0,"refusals":1' || fail "the ledger of south: $(kept andrei/south/ledger)"

title "The recorder has written down what the meters said"
kill -TERM "$pen"; end=0; wait "$pen" || end=$?; pen=""
[ $end = 0 ] || fail "exit code $end of the recorder: $(cat "$work/pen")"
head -n 1 "$work/readings/east.csv" | grep -qx 'time,load,temperature,cloud' || fail "no heading"
[ "$(grep -cE '^20[0-9-]{8}T[0-9:]{8}Z,300.000,4.500,0.400$' "$work/readings/east.csv")" -ge 5 ] || fail "no readings: $(cat "$work/readings/east.csv")"
note "$(tail -n 1 "$work/readings/north.csv")"

title "Morning"
kill -TERM "$app"; end=0; wait "$app" || end=$?; app=""
[ $end = 0 ] || fail "exit code $end"
kill -TERM "$panel"; end=0; wait "$panel" || end=$?; panel=""
[ $end = 0 ] || fail "exit code $end of the page"
grep -qF -- "-secret" "$work/panel" && fail "a password in the log of the page"
[ "$(kept andrei/watch)" = offline ] && [ "$(kept andrei/act)" = offline ] || fail "no goodbye"

title "Somebody scribbled over the journal. No further life would help, so the father says so and ends"
for f in "$work/journal"/*; do [ ! -s "$f" ] || printf 'scribble scribble scribble scribble' | dd of="$f" conv=notrunc 2> /dev/null; done
end=0; MQTT_USER=sfandrei MQTT_PASSWORD=sfandrei-secret timeout 20 "$work/sfandrei" "mqtts://localhost:$port" "$work/journal" north south east 2> "$work/scribbled" || end=$?
[ $end = 3 ] || fail "exit code $end with a broken journal: $(cat "$work/scribbled")"
[ "$(count "$work/scribbled" "draculea: act, life")" -le 2 ] && grep -q "act needs a person" "$work/scribbled" || fail "the father tried again: $(cat "$work/scribbled")"
sleep 0.2
printf '\nnight: ok. Four ghosts, one order in doubt, and the battery was told once.\n'
