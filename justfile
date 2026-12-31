export PATH := env_var('HOME') + "/.blood/bin:" + env_var('PATH')

default: ci

# Install the pinned compiler
setup:
    curl -fsSLo /tmp/blood-install.sh https://raw.githubusercontent.com/anomalyco/blood/v0.0.28/tools/install/install.sh
    sh /tmp/blood-install.sh --version 0.0.28

fetch:
    blood pkg fetch

check:
    blood check

test *args:
    blood test {{args}}

lint:
    blood lint

ci: fetch check test lint

# One night with everything that can go wrong; needs openssl, mosquitto, its clients and nats-server
night:
    tools/night.sh

# The whole plant on this machine, to look at: prints the links and runs until Ctrl-C; needs mosquitto and nats-server
show:
    tools/show.sh

# Random deaths for some seconds: `just storm 45`, or `just storm 45 SEED`
storm *args:
    tools/storm.py {{args}}

# The admin pages of both apps: `operator/` and `taram/web/`. Both have the same `flows.blood`, and the one in `operator/` counts
admin:
    cp operator/flows.blood taram/web/flows.blood
    cd operator && blood pkg fetch && blood check --all-errors && blood test && blood lint
    cd taram/web && blood pkg fetch && blood check --all-errors && blood test && blood lint
