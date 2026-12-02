#!/usr/bin/env bash
#
# daily.sh - runs one day of the Digital Games Distribution System.
#
#   ./daily.sh [-i] <sessions_dir> <input_dir> <output_dir>
#
#   sessions_dir  folder of transaction session inputs (*.inp), one file per Front End session
#   input_dir     folder holding the current files: users.txt, games.txt, collection.txt
#   output_dir    folder to create; gets the day's results (see below)
#   -i            also run one interactive session at the end, typed at the keyboard
#
# Steps (as in the Phase 6 handout):
#   1. Run the Front End once per session file, every session reading the same current files
#      and writing its own daily transaction file.
#   2. Concatenate the session files into one merged daily transaction file.
#   3. Run the Back End on the merged file, writing the new files for the next day.
#
# The two programs are run separately and only share data through text files.
#
# Results in output_dir:
#   sessions/<name>.atf            daily transaction file written by each Front End session
#   sessions/<name>.out            terminal output of each Front End session
#   merged_daily_transactions.atf  all sessions' transactions, in session order
#   backend_log.txt                Back End output (constraint and fatal errors)
#   users.txt, games.txt, collection.txt   new files for the next day
#
# Environment overrides (optional):
#   FRONTEND  path to the Front End program (default: ../frontend/phase2/frontend[.exe])
#   PYTHON    Python command for the Back End (default: python3, or python if python3 is missing)

set -u

# ---- Where things are, relative to this script ----
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_DIR="$(dirname "$SCRIPT_DIR")"
BACKEND="$REPO_DIR/backend/main.py"

usage() {
    echo "usage: $0 [-i] <sessions_dir> <input_dir> <output_dir>" >&2
    exit 1
}

# ---- Read the arguments ----
INTERACTIVE=0
if [ "${1:-}" = "-i" ]; then
    INTERACTIVE=1
    shift
fi
[ $# -eq 3 ] || usage
SESSIONS_DIR="$1"
INPUT_DIR="$2"
OUTPUT_DIR="$3"

# ---- Find the Front End, building it if needed ----
if [ -z "${FRONTEND:-}" ]; then
    FRONTEND="$REPO_DIR/frontend/phase2/frontend"
    [ -x "$FRONTEND.exe" ] && FRONTEND="$FRONTEND.exe"
fi
if [ ! -x "$FRONTEND" ]; then
    echo "Building the Front End..."
    make -s -C "$REPO_DIR/frontend/phase2" || { echo "ERROR: Front End build failed" >&2; exit 1; }
    [ -x "$FRONTEND" ] || FRONTEND="$FRONTEND.exe"
fi

# ---- Find Python for the Back End ----
# (on Windows, "python3" can be a Microsoft Store placeholder that doesn't run, so test it)
if [ -z "${PYTHON:-}" ]; then
    if python3 -c "import sys" >/dev/null 2>&1; then PYTHON=python3; else PYTHON=python; fi
fi

# ---- Check the inputs ----
for name in users.txt games.txt collection.txt; do
    [ -f "$INPUT_DIR/$name" ] || { echo "ERROR: missing $INPUT_DIR/$name" >&2; exit 1; }
done
[ -d "$SESSIONS_DIR" ] || { echo "ERROR: no sessions folder $SESSIONS_DIR" >&2; exit 1; }

mkdir -p "$OUTPUT_DIR/sessions"
rm -f "$OUTPUT_DIR"/sessions/*.atf "$OUTPUT_DIR"/sessions/*.out

USERS="$INPUT_DIR/users.txt"
GAMES="$INPUT_DIR/games.txt"
COLLECTION="$INPUT_DIR/collection.txt"

# ---- Step 1: one Front End run per session ----
# (old session files were removed above: the Front End appends to an existing file,
#  so rerunning a day would otherwise apply every transaction twice)
count=0
for session in "$SESSIONS_DIR"/*.inp; do
    [ -e "$session" ] || continue
    name="$(basename "$session" .inp)"
    "$FRONTEND" "$USERS" "$GAMES" "$COLLECTION" "$OUTPUT_DIR/sessions/$name.atf" \
        < "$session" > "$OUTPUT_DIR/sessions/$name.out" 2>&1
    if [ -s "$OUTPUT_DIR/sessions/$name.atf" ]; then
        echo "  session $name: $(grep -c . "$OUTPUT_DIR/sessions/$name.atf") transaction lines"
    else
        # The Front End only writes its transactions at logout
        echo "  WARNING: session $name wrote no transactions (does it end with logout?)"
    fi
    count=$((count + 1))
done

if [ "$INTERACTIVE" -eq 1 ]; then
    name="99_interactive"
    echo "  interactive session: type commands (login, ..., logout), then end input with Ctrl+D"
    "$FRONTEND" "$USERS" "$GAMES" "$COLLECTION" "$OUTPUT_DIR/sessions/$name.atf"
    count=$((count + 1))
fi

[ "$count" -gt 0 ] || { echo "ERROR: no sessions in $SESSIONS_DIR" >&2; exit 1; }

# ---- Step 2: merge the session files, in session order ----
MERGED="$OUTPUT_DIR/merged_daily_transactions.atf"
: > "$MERGED"
for atf in "$OUTPUT_DIR"/sessions/*.atf; do
    [ -s "$atf" ] || continue
    # Remove Windows line endings and make sure the file ends with a newline,
    # so the last line of one session never joins the first line of the next
    tr -d '\r' < "$atf" >> "$MERGED"
    [ -n "$(tail -c 1 "$MERGED")" ] && echo >> "$MERGED"
done
echo "  merged file: $(grep -c . "$MERGED") lines from $count sessions"

# ---- Step 3: run the Back End on the merged file ----
"$PYTHON" "$BACKEND" "$USERS" "$GAMES" "$COLLECTION" "$MERGED" \
    "$OUTPUT_DIR/users.txt" "$OUTPUT_DIR/games.txt" "$OUTPUT_DIR/collection.txt" \
    > "$OUTPUT_DIR/backend_log.txt" 2>&1
status=$?
sed 's/^/  backend: /' "$OUTPUT_DIR/backend_log.txt"
if [ $status -ne 0 ]; then
    echo "ERROR: Back End stopped (see $OUTPUT_DIR/backend_log.txt); no new files for the next day" >&2
    exit 1
fi
echo "  new files written to $OUTPUT_DIR"
