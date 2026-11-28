---
name: setup
description: "Set this repo up for dev-with-agents: check the environment, let each agent explore its own area, ask only what the code can't answer, and write each agent's project memory. Run once per repo, and again to refresh."
disable-model-invocation: true
---

# dev-with-agents setup

Where Matt Pocock's setup writes config files, this setup fills in **agent memory**. The plugin ships general agents with `memory: project`. For each agent, this skill writes the `## Setup` section of its `MEMORY.md` in this repo, so the agent knows how its area works *in this project*. The agents' memory lives in `.claude/agent-memory/dev-with-agents-<agent>/` and goes to git with the repo.

Agents in this version: **QA** (`dev-with-agents:qa`). Domain, Tickets and Docs come in later versions; skip them.

Two rules for the whole skill:

- **One question at a time**, always with a recommended answer the user can accept in a word. Never a batch of questions or a table to fill in. If there are many, ask the most important first, and tell the user they can say "the rest by your recommendation" at any point.
- **Agents find the facts; the user decides.** Ask only what exploring the repo can't answer.

## 1. Environment check

Run the check script from the project root:

```bash
bash "${CLAUDE_SKILL_DIR}/check-env.sh" "$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
```

It prints `OK`, `WARN` or `FAIL` per check and changes nothing. Deal with each line that isn't `OK`, in this order, one question at a time:

**auto-memory off.** Without auto memory, agents silently get no memory, so the whole plugin does nothing. Show where it is turned off (the script says), and recommend turning it on: remove `"autoMemoryEnabled": false` (or set it to `true`) in that file, or unset `CLAUDE_CODE_DISABLE_AUTO_MEMORY`. Edit the settings file only after the user says yes. If they refuse, stop the setup and say why.

**subagent-depth below 2.** Agents need to call other agents (QA asks Domain, Docs asks Domain). Recommend adding this to `.claude/settings.json` (or `~/.claude/settings.json` for all projects), then restarting Claude Code:

```json
{ "env": { "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "3" } }
```

In this version only QA exists and it doesn't call other agents, so this is a warning: continue the setup either way, and say that the later agents will need it.

**git-ignored paths, or not a git repo.** The agent memory, `.claude/lessons/` and `.claude/scripts/` must go to git, or the knowledge stays on one machine. Run `git check-ignore -v --no-index <path>` to see which rule ignores it, and offer the exact `.gitignore` exceptions. For example, when the rule is `.claude/`:

```gitignore
# was: .claude/
.claude/*
!.claude/agent-memory/
!.claude/lessons/
!.claude/scripts/
```

(A directory that is ignored as a whole can't be re-included, so a rule like `.claude/` has to become `.claude/*` first.) Write the change only after the user says yes, then run the check again. If they still don't want them in git, ask whether to go on with memory that stays on this machine only (recommended: yes, and they can add it to git later). Writing the memory somewhere else is not supported in this version. If there is no git repo, recommend `git init` and ask.

When every check is `OK` (or the user accepted a remaining warning), go on.

## 2. Look at the starting state

Read, don't assume:

- `CLAUDE.md` and `AGENTS.md` at the repo root. Is there already a `## dev-with-agents agents` block?
- `.claude/agent-memory/dev-with-agents-qa/MEMORY.md`. If it exists, this is a re-run: keep its `## Learned` section for step 5.
- `.claude/scripts/record-lesson.sh` and `.claude/lessons/`.

## 3. Let the agents explore

Call each agent with the Agent tool, **in parallel** (one message, several Agent calls), and tell each one it is the setup. In this version that is only QA:

> Agent `dev-with-agents:qa`: "This is the dev-with-agents setup, exploration mode. Explore how tests run in this repo, run them once to verify, and return your draft `## Setup` section, your open questions (most important first, each with a recommended answer) and any gaps you recorded. Do not write to your MEMORY.md."

If a previous `## Learned` exists, add it to the prompt so the agent can say which lines its new findings contradict.

## 4. Present and ask

Show the user, briefly, what each agent found (a few lines per agent, not the whole draft). Then go through the agents' open questions **one at a time**, each with its recommended answer. Fold each answer into that agent's draft.

On a re-run, also go through each `## Learned` line that contradicts the new draft, one at a time: keep the line, drop it, or move the fact into `## Setup`. Recommend whichever matches what the agent saw when it ran the tests.

## 5. Write

Show the user the final `## Setup` draft for each agent and the CLAUDE.md block, and let them change it. Then write:

1. **Agent memory.** For each agent, write `.claude/agent-memory/dev-with-agents-<agent>/MEMORY.md` as:

   ```markdown
   # <Agent> memory: <repo name>

   ## Setup
   <the confirmed draft>

   ## Learned
   <the previous Learned lines that were kept, or "_Nothing yet. The agent adds lines here as it learns._">
   ```

   Replace `## Setup` completely. Never change a `## Learned` line except as the user decided in step 4.

2. **The gap script.** Copy the plugin's script into the project so every agent and the main session use the same one, and create the gaps folder:

   ```bash
   root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
   mkdir -p "$root/.claude/scripts" "$root/.claude/lessons"
   cp "${CLAUDE_PLUGIN_ROOT}/scripts/record-lesson.sh" "$root/.claude/scripts/record-lesson.sh"
   chmod +x "$root/.claude/scripts/record-lesson.sh"
   [ -n "$(ls -A "$root/.claude/lessons")" ] || touch "$root/.claude/lessons/.gitkeep"
   ```

   On a re-run this updates the script to the plugin's current version.

3. **The CLAUDE.md block.** If `CLAUDE.md` exists, edit it; else if `AGENTS.md` exists, edit that; if neither exists, ask which one to create. If a `## dev-with-agents agents` block exists, replace it in place; never add a second one, and don't touch the rest of the file. The block:

   ```markdown
   ## dev-with-agents agents

   Each agent owns one area and keeps its project knowledge in `.claude/agent-memory/dev-with-agents-<agent>/MEMORY.md`.

   - **Tests:** run them with the `run-tests` skill (it reads QA's memory). Call the `dev-with-agents:qa` agent to diagnose a failure you can't explain, for context before writing a test, for a coverage check, and for the verdict before a PR or done. QA never fixes code.
   - **Gaps between docs and reality:** record each one with `.claude/scripts/record-lesson.sh` (see `--help`); never edit `.claude/lessons/` by hand. Keep working according to what you saw.

   Set up by `/dev-with-agents:setup` on <date>. Re-run it to refresh.
   ```

## 6. Done

Tell the user in a few lines: what each agent now knows, which files were written, and what to commit (`.claude/agent-memory/`, `.claude/lessons/`, `.claude/scripts/`, and the CLAUDE.md change). Suggest a commit; don't commit unless they ask. Mention that re-running `/dev-with-agents:setup` refreshes `## Setup` and keeps what the agents learned.
