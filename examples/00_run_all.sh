#!/bin/bash
# Run all scitex-io examples in a fresh directory and report PASS/FAIL.
set -u

usage() {
    echo "Usage: $(basename "$0") [-h|--help]"
    echo ""
    echo "Run all scitex-io examples in order in a fresh temporary directory."
    echo ""
    echo "Options:"
    echo "  -h, --help    Show this help message and exit"
}

case "${1:-}" in
-h | --help)
    usage
    exit 0
    ;;
esac

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
RUN_DIR=$(mktemp -d "${TMPDIR:-/tmp}/scitex-io-examples.XXXXXXXX") || exit 1
cp -f "$SCRIPT_DIR"/[0-9]*.py "$RUN_DIR/" || exit 1
cp -Rf "$SCRIPT_DIR/config-examples" "$RUN_DIR/" || exit 1
echo "Run directory: $RUN_DIR"
LOG_FILE="$RUN_DIR/00_run_all.sh.log"

GREEN=$'\033[0;32m'
RED=$'\033[0;31m'
RESET=$'\033[0m'

run_all() {
    echo "=== Running scitex-io examples ==="
    declare -a PASSED=()
    declare -a FAILED=()

    for script in "$RUN_DIR"/[0-9]*.py; do
        [ -f "$script" ] || continue
        name=$(basename "$script")
        echo "--- Running $name ---"
        if (cd "$RUN_DIR" && python3 "$name"); then
            PASSED+=("$name")
        else
            FAILED+=("$name")
        fi
        echo
    done

    echo "=== Summary ==="
    for n in "${PASSED[@]}"; do
        echo "${GREEN}PASS${RESET} $n"
    done
    for n in "${FAILED[@]}"; do
        echo "${RED}FAIL${RESET} $n"
    done
    echo "Passed: ${#PASSED[@]}  Failed: ${#FAILED[@]}"
    echo "=== All examples completed ==="

    if [ "${#FAILED[@]}" -gt 0 ]; then
        return 1
    fi
}

run_all 2>&1 | tee "$LOG_FILE"
status=("${PIPESTATUS[@]}")
if [ "${status[0]}" -ne 0 ]; then
    exit "${status[0]}"
fi
exit "${status[1]}"
