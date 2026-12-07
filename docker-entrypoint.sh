#!/bin/sh
set -eu

mkdir -p /app/instance
chown app:app /app/instance
if [ -e /app/instance/auxzenze.sqlite ]; then
    chown app:app /app/instance/auxzenze.sqlite
fi

exec gosu app "$@"
