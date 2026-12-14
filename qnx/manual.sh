#!/bin/sh
# Run inside an isolated guest with /tmp/dt installed.
set -eu
case "${1:-default}" in
    default) binary=/tmp/dt ;;
    threaded) binary=/tmp/dt-threaded ;;
    *) exit 2 ;;
esac
"$binary" duck blind manual &
p=$!
node=/dev/doubletake-$p
for i in 1 2 3 4; do
    tries=0
    while :; do
        checkpoint=$(cat "$node" 2>/dev/null || true)
        case "$checkpoint" in
            "$i "*) break ;;
        esac
        tries=$((tries+1))
        [ "$tries" -lt 6 ] || exit 2
        sleep 1
    done
    echo "$checkpoint"
    pidin | grep -w dt
    if [ "$i" = 2 ]; then
        if echo "1 step" > "$node"; then exit 3; fi
        echo "stale step rejected"
        echo "2 crash" > "$node"
    else
        echo "$i step" > "$node"
    fi
done
wait "$p"
