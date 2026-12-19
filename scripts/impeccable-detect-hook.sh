#!/usr/bin/env bash
# Kiro PostFileSave hook: run the Impeccable detector on changed UI files.
#
# Reads the Kiro hook JSON from stdin (contains the saved file path), runs a
# static detector pass over the repo's changed UI files, and if findings exist
# prints them to stderr and exits 2 so the agent sees them. A clean pass is
# silent (exit 0). The detector only does regex-level checks on source files;
# the full element-level audit runs against the live dev server at UI
# checkpoints (Tasks 6, 12, 15).
set -euo pipefail

cd "$(dirname "$0")/.." || exit 0

# Only react to frontend UI source files.
payload="$(cat 2>/dev/null || true)"
case "$payload" in
  *frontend/src*) ;;
  *) exit 0 ;;
esac

# Run the detector on changed files; never let a tooling hiccup block work.
out="$(npx --yes impeccable@latest detect --changed --no-advisory 2>/dev/null || true)"

# "0 findings" or empty output means clean.
if printf '%s' "$out" | grep -Eqi '([1-9][0-9]*) finding'; then
  {
    echo "Impeccable detector found UI issues in your recent change:"
    printf '%s\n' "$out"
    echo "Fix these or add an impeccable-disable comment with a reason."
  } >&2
  exit 2
fi

exit 0
