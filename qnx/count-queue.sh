#!/bin/sh
# Count the label queue from outside Double Take. The same interleaved schedule
# runs under the last-order cache and under full key history. After every
# Double Take process has exited, a separate consumer drains the spool: it
# prints each job file as a label, deletes it and counts the labels per order.
set -eu
plan="481:1:after 482:7:none 481:1:none"
log=/tmp/dt-count-$$.log
printed=/tmp/dt-printed-$$.txt
(set -C; : > "$log"; : > "$printed") || exit 2
trap 'rm -f "$log" "$printed"' EXIT
uname -sr
cksum /tmp/dt
echo "Plan $plan"
for policy in last keyed; do
    echo "Policy $policy"
    # shellcheck disable=SC2086
    DT_KEEP_QUEUE=1 /tmp/dt print "$policy" stream $plan > "$log"
    grep -E '^(command|result|observed|end) ' "$log"
    read -r label director client service session order < "$log"
    [ "$label" = start ] && [ "$order" = 481 ] || exit 2
    # Nothing from Double Take runs past this line: the shell is the consumer.
    for p in "$director" "$client" "$service" "$session"; do
        ! kill -0 "$p" 2>/dev/null || exit 2
    done
    : > "$printed"
    for file in /tmp/dt-"$session"-*.job; do
        [ -f "$file" ] || continue
        values=$(od -An -tu4 "$file")
        # shellcheck disable=SC2086  # the two numbers are split into $1 and $2 on purpose
        set -- $values
        [ "$#" = 2 ] || exit 1
        echo "label order=$1 payload=$2 file=${file#/tmp/}"
        echo "$1" >> "$printed"
        rm -f "$file"
    done
    ! ls /tmp/dt-"$session"-*.job > /dev/null 2>&1 || exit 2
    for id in 481 482; do
        echo "consumer printed $id: $(grep -c "^$id\$" "$printed" || true)"
    done
done
