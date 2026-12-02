#!/usr/bin/env bash
#
# weekly.sh - runs the Daily script five times, simulating five days of operation.
#
#   ./weekly.sh [-i <day>]
#
#   -i <day>   make that day (1 to 5) include an interactive session as well
#
# Day 1 starts from start_data/. Every later day uses the users, games and
# collection files written by the previous day's Back End run, so the files
# carry forward through the week. Each day runs its own sessions from
# sessions/day<N>/ and writes its results to runs/day<N>/ (see daily.sh).
# The week stops if any day's Back End run fails.

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INTERACTIVE_DAY=0
if [ "${1:-}" = "-i" ]; then
    INTERACTIVE_DAY="${2:-0}"
fi

previous="$SCRIPT_DIR/start_data"
for day in 1 2 3 4 5; do
    echo "=== Day $day (input: $(basename "$previous")) ==="
    flag=""
    [ "$day" = "$INTERACTIVE_DAY" ] && flag="-i"
    "$SCRIPT_DIR/daily.sh" $flag "$SCRIPT_DIR/sessions/day$day" "$previous" "$SCRIPT_DIR/runs/day$day" || {
        echo "Weekly run stopped on day $day" >&2
        exit 1
    }
    previous="$SCRIPT_DIR/runs/day$day"
done

echo "=== Week complete: final files are in $previous ==="
