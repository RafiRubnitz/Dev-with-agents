---
name: self-reflection
description: "Go over a whole session in a controlled way and record what the user taught and what the agent learned from its own actions, one file per learning in .claude/learnings/. Run it at the end of a task. For now it only collects data; nothing reads the learnings yet."
argument-hint: "[session id or path to a .jsonl; default: this session]"
disable-model-invocation: true
---

# Self-reflection

Find, across the **whole** session, what the user taught and what the agent learned from its own actions, and turn each into a file in `.claude/learnings/`, one learning per file.

For now this only builds data. Don't apply the learnings anywhere: don't edit agent memory, CLAUDE.md, skills or docs because of them, and don't ask the user to approve each one.

The session file keeps everything, even after a compact: `/compact` only adds a boundary line to the `.jsonl`, and the earlier messages stay in it. So read the file, not your context.

## 1. Find the transcript

The session is the one the user named (an id or a path). With no argument, it's this session: `${CLAUDE_SESSION_ID}`.

```bash
arg="<the id or path the user gave, else ${CLAUDE_SESSION_ID}>"
if [ -f "$arg" ]; then f="$arg"
else f=$(find "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/projects" -name "$arg.jsonl" 2>/dev/null | head -1); fi
id=$(basename "$f" .jsonl)
echo "$f"; ls "${f%.jsonl}/subagents/"*.jsonl 2>/dev/null
```

Besides the main file, subagents' transcripts sit in `<session>/subagents/agent-*.jsonl`. Include them: what the agents learned from their actions is in there.

If the file isn't found (`$f` is empty), say so and stop. Claude Code deletes transcripts after `cleanupPeriodDays` (default 30).

## 2. Split it into chunks

```bash
out="${TMPDIR:-/tmp}/self-reflection-$id"
node "${CLAUDE_PLUGIN_ROOT}/scripts/session-chunks.mjs" "$f" "$out"
# and for each subagent transcript:
node "${CLAUDE_PLUGIN_ROOT}/scripts/session-chunks.mjs" "<agent-file>.jsonl" "$out/<agent-name>"
```

Each prints its chunks as JSON: path, first and last transcript line. Chunks break at compact boundaries and by size, and every line keeps its `L<n>` line number.

If no transcript yields any chunk (an empty session, or only system lines), tell the user there was nothing to read, and stop.

## 3. Read every chunk

Call the `dev-with-agents:session-reader` agent once per chunk, with only the chunk's path. Run them in parallel, a few at a time. Each reads its whole chunk and returns a JSON array of candidates: `source`, `lines`, `quote`, `learning`. Keep track of which transcript each chunk came from (`main`, or the subagent file's name such as `agent-a4a8cabf99c69eb7d`).

Don't read the chunks yourself instead: a fresh reader per chunk is what makes the pass controlled.

## 4. Merge

Put all candidates together and remove duplicates: the same learning found in several chunks, or by a subagent and the main session, becomes one, with the clearest evidence. Don't merge two learnings just because they're about the same topic. When the user later corrects or narrows something they taught ("no, that's only for new functions"), the earlier version is no longer true: keep only the corrected learning, with the lines of both messages (`L33,L52`) and the quote from the correction. Drop anything that is only the state of the work, not something learned.

Then check what earlier runs already recorded from this session:

```bash
grep -l "^evidence: <session id> " .claude/learnings/*.md 2>/dev/null
```

Read those files, and drop every candidate that says the same thing as one of them, even when its quote or lines differ. The script catches only exact repeats; you catch the reworded ones.

## 5. Record

For each learning, run:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/record-learning.sh" --source <user|action> \
  --session "<session id>" --transcript "<main | agent-…>" --lines "<L…>" \
  --quote "<quote>" --learning "<learning>"
```

The script fills in the date, repo and branch, refuses a learning without evidence, and refuses one already recorded from the same session with the same quote (exit 3: skip it, it's from an earlier run). Two learnings from the same message need different quotes: quote the part of the message each one comes from. Never write, edit or delete files in `.claude/learnings/` by hand; if something there looks wrong, tell the user.

## 6. Report

Tell the user in a few lines: which session, how many chunks were read, how many learnings were recorded (from the user, from actions), how many were skipped as already recorded, and the folder. Show three or four examples. Suggest committing `.claude/learnings/`.

Clean up the chunk folder.
