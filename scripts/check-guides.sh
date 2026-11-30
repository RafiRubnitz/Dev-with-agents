#!/usr/bin/env bash
# Check that every guide has all the sections of its agent's TEMPLATE.md.
# Usage: check-guides.sh [guides-dir ...]
#   default: the plugin's guides/ and, if present, the project's .claude/guides/
# Files named TEMPLATE.md or *-FORMAT.md are not guides and are skipped.
# Exit 1 if any guide is missing a section.

set -u
shopt -s nullglob
here="$(cd "$(dirname "$0")/.." && pwd)"
dirs=("$@")
if [ ${#dirs[@]} -eq 0 ]; then
  dirs=("$here/guides")
  [ -d .claude/guides ] && dirs+=(".claude/guides")
fi

status=0
for root in "${dirs[@]}"; do
  for agentdir in "$root"/*/; do
    agent=$(basename "$agentdir")
    template="$here/guides/$agent/TEMPLATE.md"
    [ -f "$template" ] || { echo "SKIP $agentdir: no template for agent '$agent'"; continue; }
    mapfile -t sections < <(grep -E '^## ' "$template")
    for guide in "$agentdir"*.md; do
      name=$(basename "$guide")
      [ "$name" = "TEMPLATE.md" ] && continue
      case "$name" in *-FORMAT.md) continue ;; esac
      missing=()
      for s in "${sections[@]}"; do
        grep -qxF "$s" "$guide" || missing+=("${s#\#\# }")
      done
      if [ ${#missing[@]} -gt 0 ]; then
        echo "FAIL $guide: missing ${missing[*]}"
        status=1
      else
        echo "OK   $guide"
      fi
    done
  done
done
exit $status
