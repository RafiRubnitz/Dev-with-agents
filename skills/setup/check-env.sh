#!/usr/bin/env bash
# Environment check for dev-with-agents setup.
# Prints one line per check: OK | WARN | FAIL, then a short reason.
# Exit code: 0 when nothing FAILed, 1 otherwise. It never changes anything.
#
# Usage: check-env.sh [project-dir]

set -u
PROJECT="${1:-$PWD}"
cd "$PROJECT" || { echo "FAIL project: cannot cd to $PROJECT"; exit 1; }

status=0
fail() { echo "FAIL $1"; status=1; }
warn() { echo "WARN $1"; }
ok()   { echo "OK   $1"; }

# --- 1. Auto memory -------------------------------------------------------
# Agent `memory: project` silently does nothing when auto memory is off.
am_off=""
if [ -n "${CLAUDE_CODE_DISABLE_AUTO_MEMORY:-}" ] && [ "${CLAUDE_CODE_DISABLE_AUTO_MEMORY}" != "0" ]; then
  am_off="env CLAUDE_CODE_DISABLE_AUTO_MEMORY=${CLAUDE_CODE_DISABLE_AUTO_MEMORY}"
fi
# Settings files from lowest to highest precedence: the last one that sets it wins.
am_setting=""
for f in "$HOME/.claude/settings.json" ".claude/settings.json" ".claude/settings.local.json"; do
  [ -f "$f" ] || continue
  if grep -Eq '"autoMemoryEnabled"[[:space:]]*:[[:space:]]*false' "$f"; then am_setting="false:$f"
  elif grep -Eq '"autoMemoryEnabled"[[:space:]]*:[[:space:]]*true' "$f"; then am_setting="true:$f"; fi
done
if [ "${am_setting%%:*}" = "false" ]; then
  am_off="${am_off:+$am_off; }autoMemoryEnabled=false in ${am_setting#*:}"
fi
if [ -n "$am_off" ]; then
  fail "auto-memory: off ($am_off). Agents will get no memory at all."
else
  ok   "auto-memory: on"
fi

# --- 2. Subagent spawn depth ----------------------------------------------
# Agents calling agents (QA -> Domain, Docs -> Domain) need depth >= 2.
depth="${CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH:-}"
if [ -z "$depth" ]; then
  ok   "subagent-depth: not set (Claude Code default is 3)"
elif ! [[ "$depth" =~ ^[0-9]+$ ]]; then
  warn "subagent-depth: CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH='$depth' is not a number"
elif [ "$depth" -lt 2 ]; then
  warn "subagent-depth: CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=$depth, needs 2 or more for agents to call other agents."
else
  ok   "subagent-depth: $depth"
fi

# --- 3. Transcripts kept long enough for self-reflection ------------------
# Claude Code deletes session transcripts after cleanupPeriodDays (default 30).
days=""
for f in "$HOME/.claude/settings.json" ".claude/settings.json" ".claude/settings.local.json"; do
  [ -f "$f" ] || continue
  v=$(grep -oE '"cleanupPeriodDays"[[:space:]]*:[[:space:]]*[0-9]+' "$f" | grep -oE '[0-9]+$' || true)
  [ -n "$v" ] && days="$v" && src="$f"
done
if [ -z "$days" ]; then
  warn "transcripts: cleanupPeriodDays not set, so sessions are deleted after 30 days. Raise it if you want to reflect on older sessions."
elif [ "$days" -lt 30 ]; then
  warn "transcripts: cleanupPeriodDays=$days in $src. Sessions are deleted after $days days."
else
  ok   "transcripts: kept $days days ($src)"
fi

# --- 4. Git tracks agent memory, lessons, learnings and project guides ------
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  fail "git: $PROJECT is not a git repository. Agent memory would not be shared."
else
  # Probe paths: files that do not need to exist for check-ignore to answer.
  for probe in \
    ".claude/agent-memory/dev-with-agents-domain/MEMORY.md" \
    ".claude/agent-memory/dev-with-agents-qa/MEMORY.md" \
    ".claude/agent-memory/dev-with-agents-tickets/MEMORY.md" \
    ".claude/agent-memory/dev-with-agents-docs/MEMORY.md" \
    ".claude/lessons/example.md" \
    ".claude/learnings/example.md" \
    ".claude/guides/tickets/example.md" \
    ".claude/scripts/record-lesson.sh"; do
    if rule=$(git check-ignore -v --no-index "$probe" 2>/dev/null); then
      fail "git-ignored: $probe is ignored by: ${rule%%	*}"
    else
      ok   "git-tracked: $probe"
    fi
  done
fi

exit $status
