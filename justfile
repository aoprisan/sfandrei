export PATH := env_var('HOME') + "/.blood/bin:" + env_var('PATH')

default: ci

# Install the pinned compiler
setup:
    curl -fsSLo /tmp/blood-install.sh https://raw.githubusercontent.com/anomalyco/blood/v0.0.27/tools/install/install.sh
    sh /tmp/blood-install.sh --version 0.0.27

fetch:
    blood pkg fetch

check:
    blood check

test *args:
    blood test {{args}}

ci: fetch check test

# One night with everything that can go wrong; needs openssl, mosquitto, its clients and nats-server
night:
    tools/night.sh

# The whole plant on this machine, to look at: prints the links and runs until Ctrl-C; needs mosquitto and nats-server
show:
    tools/show.sh

# Random deaths for some seconds: `just storm 45`, or `just storm 45 SEED`
storm *args:
    tools/storm.py {{args}}
