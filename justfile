export PATH := env_var('HOME') + "/.blood/bin:" + env_var('PATH')

default: ci

# Install the pinned compiler
setup:
    curl -fsSLo /tmp/blood-install.sh https://raw.githubusercontent.com/anomalyco/blood/v0.0.25/tools/install/install.sh
    sh /tmp/blood-install.sh --version 0.0.25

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

# Random deaths for some seconds: `just storm 45`, or `just storm 45 SEED`
storm *args:
    tools/storm.py {{args}}
