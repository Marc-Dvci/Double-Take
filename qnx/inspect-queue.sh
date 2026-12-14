#!/bin/sh
# Read the spool directly at both AFTER stops, outside the harness.
set -eu
log=/tmp/dt-inspect-$$.log
(set -C; : > "$log") || exit 2
trap 'rm -f "$log"' EXIT
uname -sr
cksum /tmp/dt
for policy in blind keyed; do
    echo "Policy $policy"
    /tmp/dt print "$policy" manual > "$log" &
    director=$!
    node=/dev/doubletake-$director
    for i in 1 2 3 4; do
        tries=0
        while :; do
            stop=$(cat "$node" 2>/dev/null || true)
            case "$stop" in
                "$i "*) break ;;
            esac
            tries=$((tries+1))
            [ "$tries" -lt 12 ] || { cat "$log"; exit 2; }
            sleep 1
        done
        echo "$stop"
        if [ "$i" = 2 ] || [ "$i" = 4 ]; then
            read -r label owner client service session order < "$log"
            [ "$label" = start ] && [ "$owner" = "$director" ] && [ "$order" = 481 ] || exit 2
            set -- /tmp/dt-"$session"-*.job
            expected=1
            if [ "$policy" = blind ] && [ "$i" = 4 ]; then expected=2; fi
            [ "$#" = "$expected" ] || exit 1
            for file in "$@"; do
                cksum "$file"
                values=$(od -An -tu4 "$file")
                echo "$values"
                set -- $values
                [ "$#" = 2 ] && [ "$1" = 481 ] && [ "$2" = 1 ] || exit 1
            done
        fi
        if [ "$i" = 2 ]; then
            echo "2 crash" > "$node"
        else
            echo "$i step" > "$node"
        fi
    done
    wait "$director"
    cat "$log"
done
