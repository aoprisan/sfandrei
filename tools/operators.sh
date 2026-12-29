#!/bin/sh
# Prints tools/nats.conf with an account for each person in place of `operator`:
#
#   tools/operators.sh ana ben > room/nats.conf
#
# The password of ana is then in ANA_PASSWORD, and that of ann-marie in ANN_MARIE_PASSWORD.
set -eu
[ $# -gt 0 ] || { echo "operators: which names?" >&2; exit 2; }
seen=" desk viewer "
for name in "$@"; do
    # Every one of these characters is an ordinary one for NATS, for the shell and for sed.
    case "$name" in *[!A-Za-z0-9_-]* | [!A-Za-z]*) echo "operators: $name is no name. Take letters, digits, - and _, and begin with a letter" >&2; exit 2;; esac
    # Names that differ only in - and _, or in capitals, would share a password.
    key=$(echo "$name" | tr 'A-Z-' 'a-z_')
    case "$seen" in *" $key "*) echo "operators: $name is there already, or is too much like another one" >&2; exit 2;; esac
    seen="$seen$key "
done
conf="$(dirname "$0")/nats.conf"
first=$(grep -n '{ user: operator,' "$conf" | cut -d: -f1)
last=$(awk -v from="$first" 'NR > from && /^    } }/ { print NR; exit }' "$conf")
[ -n "$first" ] && [ -n "$last" ] || { echo "operators: nats.conf has no operator" >&2; exit 1; }
head -n "$((first - 1))" "$conf"
for name in "$@"; do
    secret=$(echo "$name" | tr 'a-z-' 'A-Z_')_PASSWORD
    sed -n "${first},${last}p" "$conf" | sed -e "s/user: operator,/user: $name,/" -e "s/OPERATOR_PASSWORD/$secret/" -e "s/\\.operator\"/.$name\"/g"
done
tail -n "+$((last + 1))" "$conf"
