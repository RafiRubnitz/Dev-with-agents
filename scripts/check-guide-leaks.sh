#!/usr/bin/env bash
# Look for project-specific details in a guide before it goes to the plugin as a PR.
# A guide says how a system works in general; how one project uses it belongs in
# that agent's memory. This script only finds candidates; a person decides.
#
# Usage: check-guide-leaks.sh <guide.md> [--project <dir>] [--term <word>]...
#   --project  the project root (default: the git top level, or the current dir).
#              Its folder name and its git remotes' owner/repo names are searched for.
#   --term     an extra word to search for (a label, a team or product name). Repeatable.
# Prints "LEAK <line>: <what>" per hit and exits 1, or prints "OK" and exits 0.

set -u
guide="" project="" terms=()
while [ $# -gt 0 ]; do
  case "$1" in
    --project|--term) [ $# -ge 2 ] || { echo "check-guide-leaks: $1 needs a value" >&2; exit 2; } ;;
  esac
  case "$1" in
    --project) project="$2"; shift 2 ;;
    --term) terms+=("$2"); shift 2 ;;
    -h|--help) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    --*) echo "check-guide-leaks: unknown flag $1" >&2; exit 2 ;;
    *) [ -z "$guide" ] || { echo "check-guide-leaks: one guide at a time" >&2; exit 2; }; guide="$1"; shift ;;
  esac
done
[ -n "$guide" ] || { echo "usage: check-guide-leaks.sh <guide.md> [--project <dir>] [--term <word>]..." >&2; exit 2; }
[ -f "$guide" ] || { echo "check-guide-leaks: no such file: $guide" >&2; exit 2; }
[ -n "$project" ] || project="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"

# Names that identify this project: its folder, and owner/repo of each git remote.
names=("$(basename "$project")")
while read -r url; do
  [ -n "$url" ] || continue
  path="${url%.git}"; path="${path##*[:/]github.com[:/]}"; path="${path##*[:/]gitlab.com[:/]}"
  case "$path" in */*) names+=("${path%%/*}" "${path##*/}") ;; esac
done < <(git -C "$project" remote -v 2>/dev/null | awk '{print $2}' | sort -u)

found=0
hit() { echo "LEAK $1: $2"; found=1; }

# Auto-found names shorter than 3 characters match too much; --term words always count.
search() { while IFS=: read -r n _; do hit "$n" "\"$1\""; done < <(grep -niwF -- "$1" "$guide"); }
for w in "${names[@]}"; do [ ${#w} -ge 3 ] && search "$w"; done
for w in ${terms[@]+"${terms[@]}"}; do [ -n "$w" ] && search "$w"; done
# Absolute paths to someone's machine, and email addresses.
while IFS=: read -r n _; do hit "$n" "a local absolute path"; done \
  < <(grep -nE '(/home/[A-Za-z0-9._-]+|/Users/[A-Za-z0-9._-]+|[A-Za-z]:\\Users\\)' "$guide")
while IFS=: read -r n _; do hit "$n" "an email address"; done \
  < <(grep -nE '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}' "$guide")

[ $found -eq 0 ] && echo "OK"
exit $found
