#!/bin/sh
# Puts the three pages with the made-up plant of ui/demo.js into the folder $1, for the picture book on the web.
set -eu
cd "$(dirname "$0")/.."
mkdir -p "$1"
cp ui/app.css ui/app.js ui/common.js ui/demo.js ui/flow.css ui/flow.js ui/whatif.css ui/whatif.js "$1"
for page in index flow whatif; do
    sed -e 's|<script src="common.js"|<script src="demo.js" defer></script>\n&|' -e 's|href="flow"|href="flow.html"|' -e 's|href="whatif"|href="whatif.html"|' "ui/$page.html" > "$1/$page.html"
    grep -q 'demo.js' "$1/$page.html"
done
