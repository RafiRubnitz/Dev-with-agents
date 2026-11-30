#!/usr/bin/env bash
# Record one learning from a session into .claude/learnings/, one file per learning.
# The self-reflection skill is the only writer; never edit .claude/learnings/ by hand.
#
# Usage:
#   record-learning.sh --source user|action --session <session-id> --lines "L120-L134" \
#     --quote "<short verbatim quote>" --learning "<the learning, free text>" \
#     [--transcript agent-a4a8cabf99c69eb7d]   # when the evidence is in a subagent's transcript
#
# --source: user = the user taught it; action = learned from the agent's own actions.
# Date, repo and branch are filled in automatically. A learning without evidence is refused,
# and so is a second learning with the same session, transcript and quote.

set -euo pipefail

src="" session="" lines="" quote="" learning="" transcript="main"
while [ $# -gt 0 ]; do
  case "$1" in -h|--help) ;; --*) if [ $# -lt 2 ]; then echo "record-learning: $1 needs a value" >&2; exit 2; fi ;; esac
  case "$1" in
    --source) src="$2"; shift 2 ;;
    --session) session="$2"; shift 2 ;;
    --lines) lines="$2"; shift 2 ;;
    --quote) quote="$2"; shift 2 ;;
    --learning) learning="$2"; shift 2 ;;
    --transcript) transcript="$2"; shift 2 ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
    *) echo "record-learning: unknown flag $1" >&2; exit 2 ;;
  esac
done

missing=()
for v in src session lines quote learning; do
  [ -n "$(printf '%s' "${!v}" | tr -d '[:space:]')" ] || missing+=("$v")
done
if [ ${#missing[@]} -gt 0 ]; then
  echo "record-learning: refused, missing: ${missing[*]} (evidence is required)" >&2
  exit 2
fi
case "$src" in user|action) ;; *) echo "record-learning: --source must be user or action" >&2; exit 2 ;; esac

root=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
dir="$root/.claude/learnings"
mkdir -p "$dir"

key="evidence: $session $transcript $lines"
qline="> $(printf '%s' "$quote" | tr '\n' ' ')"
# Same session and transcript AND the same verbatim quote = the same learning from an
# earlier run, even if that run cited a slightly different line range. Two different
# learnings from one message share lines but not quotes.
for f in "$dir"/*.md; do
  [ -f "$f" ] || continue
  if grep -q "^evidence: $session $transcript " "$f" && grep -qxF "$qline" "$f"; then
    echo "record-learning: already recorded from the same evidence: $f" >&2
    exit 3
  fi
done

remote=$(git -C "$root" remote get-url origin 2>/dev/null || true)
repo=$(printf '%s' "${remote:-$root}" | sed -E 's#\.git$##; s#^.*[:/]([^/]+/[^/]+)$#\1#')
branch=$(git -C "$root" branch --show-current 2>/dev/null || true)
[ -n "$branch" ] || branch="(none)"

slug=$(printf '%s' "$learning" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+|-+$//g' | cut -d- -f1-8 | cut -c1-60)
# A learning with no Latin letters (Hebrew, say) gets a short hash, so names stay distinct.
[ -n "$slug" ] || slug="learning-$(printf '%s' "$learning" | cksum | cut -c1-8 | tr -d ' ')"
day=$(date +%Y-%m-%d)
file="$dir/$day-$slug.md"
n=2
while [ -e "$file" ]; do file="$dir/$day-$slug-$n.md"; n=$((n+1)); done

{
  echo "---"
  echo "source: $src"
  echo "$key"
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "repo: $repo"
  echo "branch: $branch"
  echo "---"
  echo
  printf '%s\n' "$learning"
  echo
  printf '%s\n' "$qline"
} > "$file"

echo "$file"
