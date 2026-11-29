#!/usr/bin/env bash
# Record one gap between what is written (docs, memory, a guide) and what
# actually happens. Agents never edit .claude/lessons/ by hand; they run this.
# The dev-with-agents setup copies this file to .claude/scripts/record-lesson.sh.
#
# Usage:
#   record-lesson.sh --agent qa --title "test:unit needs docker" \
#     --source "README.md:42" --says "npm test runs offline" \
#     --actual "npm test fails without docker" \
#     --evidence-cmd "npm test" --evidence-out "Error: connect ECONNREFUSED ..."
#
# Every flag is required. A record without evidence is refused.
#
# Close one:  record-lesson.sh close .claude/lessons/<file>.md --resolution "..." [--by docs]

set -euo pipefail

# Close a lesson:  record-lesson.sh close <lesson-file> --resolution "what was done" [--by docs]
if [ "${1:-}" = "close" ]; then
  file="${2:-}"; shift 2 || true
  resolution="" by="unknown"
  while [ $# -gt 0 ]; do
    case "$1" in --*) if [ $# -lt 2 ]; then echo "record-lesson close: $1 needs a value" >&2; exit 2; fi ;; esac
    case "$1" in
      --resolution) resolution="$2"; shift 2 ;;
      --by) by="$2"; shift 2 ;;
      *) echo "record-lesson close: unknown flag $1" >&2; exit 2 ;;
    esac
  done
  [ -f "$file" ] || { echo "record-lesson close: no such lesson: $file" >&2; exit 2; }
  [ -n "$(printf '%s' "$resolution" | tr -d '[:space:]')" ] || { echo "record-lesson close: refused, --resolution is required" >&2; exit 2; }
  grep -q '^status: open$' "$file" || { echo "record-lesson close: $file is not open" >&2; exit 2; }
  sed -i.bak 's/^status: open$/status: closed/' "$file" && rm -f "$file.bak"
  printf '\n## Resolution\n%s: %s (by %s)\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$resolution" "$by" >> "$file"
  echo "$file"
  exit 0
fi

force=0 agent="" title="" source="" says="" actual="" ecmd="" eout=""
while [ $# -gt 0 ]; do
  case "$1" in --force|-h|--help) ;; --*) if [ $# -lt 2 ]; then echo "record-lesson: $1 needs a value" >&2; exit 2; fi ;; esac
  case "$1" in
    --agent) agent="$2"; shift 2 ;;
    --title) title="$2"; shift 2 ;;
    --source) source="$2"; shift 2 ;;
    --says) says="$2"; shift 2 ;;
    --actual) actual="$2"; shift 2 ;;
    --evidence-cmd) ecmd="$2"; shift 2 ;;
    --evidence-out) eout="$2"; shift 2 ;;
    --force) force=1; shift ;;
    -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
    *) echo "record-lesson: unknown flag $1" >&2; exit 2 ;;
  esac
done

missing=()
for v in agent title source says actual ecmd eout; do
  [ -n "$(printf '%s' "${!v}" | tr -d '[:space:]')" ] || missing+=("$v")
done
if [ ${#missing[@]} -gt 0 ]; then
  echo "record-lesson: refused, missing: ${missing[*]} (evidence is required)" >&2
  exit 2
fi

title=$(printf '%s' "$title" | tr '\n' ' ')
source=$(printf '%s' "$source" | tr '\n' ' ')

root=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
dir="$root/.claude/lessons"
mkdir -p "$dir"

# One open lesson per source: point to the existing one instead of duplicating it.
if [ "$force" != 1 ]; then
  for f in "$dir"/*.md; do
    [ -f "$f" ] || continue
    if grep -qx 'status: open' "$f" && grep -qxF "source: $source" "$f"; then
      echo "record-lesson: an open lesson already covers $source: $f (pass --force to add another)" >&2
      exit 3
    fi
  done
fi

slug=$(printf '%s' "$title" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+|-+$//g' | cut -c1-60)
# A title with no Latin letters (Hebrew, say) gets a short hash, so names stay distinct.
[ -n "$slug" ] || slug="gap-$(printf '%s' "$title" | cksum | cut -d' ' -f1)"
day=$(date +%Y-%m-%d)
file="$dir/$day-$slug.md"
n=2
while [ -e "$file" ]; do file="$dir/$day-$slug-$n.md"; n=$((n+1)); done

cat > "$file" <<EOF
---
title: $title
found_by: $agent
found_at: $(date -u +%Y-%m-%dT%H:%M:%SZ)
source: $source
status: open
---

## What the source says
$says

## What actually happens
$actual

## Evidence
\`\`\`
\$ $ecmd
$eout
\`\`\`
EOF

echo "$file"
