#!/usr/bin/env bash
# Extract a project's closed-issue memory into a small, analysis-ready dataset.
#
# Usage:
#   extract_issues.sh <output-dir> <bd|gh|<path-to-json>>
#
# Supported tracker adapters (pass one explicitly):
#   bd   - Beads CLI (`bd list --status closed --json`)
#   gh   - GitHub CLI (`gh issue list --state closed --limit 2000 ...`)
#   path - a JSON file containing an array of issue-like objects
#
# Outputs in <output-dir>:
#   all.json       - normalized array: id, title, description, close_reason,
#                    issue_type, labels, created_at
#   bugs.json      - issue_type == bug
#   decisions.json - issue_type == decision (or title starts with D-)
#   refactors.json - consolidation-shaped findings (one X / delete / canonical ...)
#   counts.txt     - counts per bucket
#
# Requires jq, plus bd or gh when those adapters are selected. Nothing is
# written outside the output dir.

set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "usage: extract_issues.sh <output-dir> <bd|gh|path-to-json>" >&2
  exit 2
fi

out=$1
tracker=$2
mkdir -p "$out"

command -v jq >/dev/null 2>&1 || { echo "jq is required" >&2; exit 2; }
case "$tracker" in
  bd) command -v bd >/dev/null 2>&1 || { echo "bd is required" >&2; exit 2; } ;;
  gh) command -v gh >/dev/null 2>&1 || { echo "gh is required" >&2; exit 2; } ;;
esac

normalize() {
  # Accept either the beads shape or the gh shape and produce one shape.
  jq 'map({
    id:          (.id // (.number|tostring) // ""),
    title:       (.title // ""),
    description: (.description // .body // ""),
    close_reason:(.close_reason // .stateReason // ""),
    issue_type:  (.issue_type // (if (.title|test("^D-|decision";"i")) then "decision" else "task" end)),
    labels:      (.labels // [] | map(if type == "object" then (.name // "") else . end)),
    created_at:  (.created_at // .createdAt // "")
  })'
}

case "$tracker" in
  bd)
    bd list --status closed --json | normalize > "$out/all.json"
    ;;
  gh)
    gh issue list --state closed --limit 2000 \
      --json number,title,body,labels,closedAt,stateReason | normalize > "$out/all.json"
    ;;
  *)
    [ -f "$tracker" ] || { echo "no such JSON file: $tracker" >&2; exit 2; }
    normalize < "$tracker" > "$out/all.json"
    ;;
esac

jq '[.[] | select(.issue_type == "bug")]' \
  "$out/all.json" > "$out/bugs.json"
jq '[.[] | select(.issue_type == "decision" or (.title | test("^D[0-9-]+|^D-")))]' \
  "$out/all.json" > "$out/decisions.json"
jq '[.[] | select(.title | test("one |refactor|refactoring|consolidat|delete|canonical|shared|single"; "i"))]' \
  "$out/all.json" > "$out/refactors.json"

{
  echo "all=$(jq length "$out/all.json")"
  echo "bugs=$(jq length "$out/bugs.json")"
  echo "decisions=$(jq length "$out/decisions.json")"
  echo "refactors=$(jq length "$out/refactors.json")"
} > "$out/counts.txt"

cat "$out/counts.txt"
echo "wrote $out/{all,bugs,decisions,refactors}.json"
