---
name: setup
description: "Set this repo up for dev-with-agents: check the environment, let each agent explore its own area, ask only what the code can't answer, and write each agent's project memory. Run once per repo, and again to refresh."
disable-model-invocation: true
---

# dev-with-agents setup

Where Matt Pocock's setup writes config files, this setup fills in **agent memory**. The plugin ships general agents with `memory: project`. For each agent, this skill writes the `## Setup` section of its `MEMORY.md` in this repo, so the agent knows how its area works *in this project*. The agents' memory lives in `.claude/agent-memory/dev-with-agents-<agent>/` and goes to git with the repo.

The four agents, each owning one area:

| Agent | Owns | Memory |
|---|---|---|
| `dev-with-agents:domain` | what the project is, its terms, where things live and why | `dev-with-agents-domain` |
| `dev-with-agents:qa` | how tests run, where failures show, how to diagnose them | `dev-with-agents-qa` |
| `dev-with-agents:tickets` | where tickets live and how to read their state | `dev-with-agents-tickets` |
| `dev-with-agents:docs` | how docs are organized; sole writer of the glossary and decisions | `dev-with-agents-docs` |

Each system an agent works with has a guide in the plugin's `guides/<agent>/` (how the system works in general). The memory says how *this* project uses it, and which guides to load. A project can override a guide with `.claude/guides/<agent>/<system>.md`.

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

Without it, QA and Docs can't ask Domain (the Docs agent's gap check needs it), and they fall back to reading files themselves, which is weaker. It is still a warning: continue the setup either way, and say what won't work until it's fixed. The variable takes effect only after a restart, so the rest of this setup runs with the current depth (the setup itself only needs depth 1).

**transcripts kept 30 days or less.** The `self-reflection` skill reads session transcripts, and Claude Code deletes them after `cleanupPeriodDays` (default 30). Offer to raise it, recommending 365, in `~/.claude/settings.json` (`{ "cleanupPeriodDays": 365 }`). It's a warning: continue either way.

**git-ignored paths, or not a git repo.** The agent memory, `.claude/lessons/`, `.claude/learnings/`, `.claude/guides/` and `.claude/scripts/` must go to git, or the knowledge stays on one machine. Run `git check-ignore -v --no-index <path>` to see which rule ignores it, and offer the exact `.gitignore` exceptions. For example, when the rule is `.claude/`:

```gitignore
# was: .claude/
.claude/*
!.claude/agent-memory/
!.claude/lessons/
!.claude/learnings/
!.claude/guides/
!.claude/scripts/
```

(A directory that is ignored as a whole can't be re-included, so a rule like `.claude/` has to become `.claude/*` first.) Write the change only after the user says yes, then run the check again. If they still don't want them in git, ask whether to go on with memory that stays on this machine only (recommended: yes, and they can add it to git later). Writing the memory somewhere else is not supported in this version. If there is no git repo, recommend `git init` and ask.

When every check is `OK` (or the user accepted a remaining warning), go on.

## 2. Look at the starting state

Read, don't assume:

- `CLAUDE.md` and `AGENTS.md` at the repo root. Is there already a `## dev-with-agents agents` block?
- `.claude/agent-memory/dev-with-agents-<agent>/MEMORY.md` for each of the four agents. If one exists, this is a re-run for that agent: keep its `## Learned` section for step 5.
- `.claude/guides/`: if the project has its own guides (usually written by `/dev-with-agents:add-guide`), check them with `bash "${CLAUDE_PLUGIN_ROOT}/scripts/check-guides.sh" .claude/guides` and tell the user about any that fail. List them per agent: step 3 passes each agent its project guides.
- `.claude/scripts/record-lesson.sh` and `.claude/lessons/`.

## 3. Let the agents explore

Call all four agents with the Agent tool **in parallel** (one message, four Agent calls), and tell each one it is the setup. Each prompt starts with: "This is the dev-with-agents setup, exploration mode. Do not write to your MEMORY.md, and do not record gaps: return them instead, each with source, what it says, what actually happens and the evidence. Return your draft `## Setup` section, your open questions (most important first, each with a recommended answer), and the gaps." Then add:

- `dev-with-agents:domain`: "Find what the project does, its main modules, where docs are, which knowledge sources exist, and project terms missing from the glossary (as draft entries)."
- `dev-with-agents:qa`: "Find how tests run here, and run them once to verify."
- `dev-with-agents:tickets`: "Find where tickets live and how to read their state, and try the list command once. If there is no ticket system, say so and recommend one."
- `dev-with-agents:docs`: "Find how docs are organized here, and where the glossary and decisions live."

If the project has guides in `.claude/guides/<agent>/`, add to that agent's prompt: "This project has its own guides: <names>. A project guide wins over a plugin guide of the same name; name the ones that apply in your `Guides:` line." If a system has no guide anywhere, the agent should say so instead of guessing: "<system> has no guide".

If a previous `## Learned` exists, add it to the prompt so the agent can say which lines its new findings contradict.

## 4. Present and ask

Show the user, briefly, what each agent found (two or three lines per agent, not the whole drafts). Then go through all the agents' open questions **one at a time**, the most important first across agents, each with its recommended answer. Fold each answer into that agent's draft.

Three questions come up when something is missing. Ask each only if exploration found it missing:

- **No ticket system** (from Tickets): which one to set up. Recommend the one that fits where the repo is hosted (GitHub Issues for a GitHub remote, GitLab Issues for GitLab), and offer local markdown files, or a system the user describes. The user approves in a word.
- **A system with no guide** (from any agent, for example tickets in Jira): there is no plugin or project guide for it. Don't write one here. Tell the user to run `/dev-with-agents:add-guide <system> [docs link]` and then re-run this setup, and continue the setup without it (recommended). Until then that agent works by exploring the system directly.
- **No docs** (from Docs): whether to set up the structure from the docs guide's `## Set up` (recommended: yes, created lazily as content arrives).
- **No knowledge source beyond files** (from Domain): whether to set one up (recommended: not now; Domain works by reading files).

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

   Each `## Setup` must name the guides the agent should load (for example `Guides: github`), so the agent loads only those.

2. **What the user agreed to set up.** For a ticket system, follow the `## Set up` section of its guide (`${CLAUDE_PLUGIN_ROOT}/guides/tickets/<system>.md`), then run its list command once to check it works. For a system with no guide, don't set it up or write a guide here: that is `/dev-with-agents:add-guide`, then a re-run of this setup. For docs, create only what the user agreed to, following `guides/docs/repo-files.md`. Update the agent's draft to match what now exists.

3. **The gap script.** Copy the plugin's script into the project so every agent and the main session use the same one, and create the gaps folder:

   ```bash
   root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
   mkdir -p "$root/.claude/scripts" "$root/.claude/lessons"
   cp "${CLAUDE_PLUGIN_ROOT}/scripts/record-lesson.sh" "$root/.claude/scripts/record-lesson.sh"
   chmod +x "$root/.claude/scripts/record-lesson.sh"
   [ -n "$(ls -A "$root/.claude/lessons")" ] || touch "$root/.claude/lessons/.gitkeep"
   ```

   On a re-run this updates the script to the plugin's current version.

   Then record the gaps the agents returned, **once each**: several agents often find the same gap, so merge those (same source, same claim) into one record, crediting the agent that brought the best evidence. Skip a gap that already has an open lesson with the same source (`grep -l '^status: open' .claude/lessons/*.md | xargs -r grep -l '^source: <source>'`).

4. **Glossary terms and docs.** If the user approved draft glossary entries from Domain, call `dev-with-agents:docs` once with them to write; it is the only writer of the glossary. Don't write `GLOSSARY.md` yourself.

5. **The CLAUDE.md block.** If `CLAUDE.md` exists, edit it; else if `AGENTS.md` exists, edit that; if neither exists, ask which one to create. If a `## dev-with-agents agents` block exists, replace it in place; never add a second one, and don't touch the rest of the file. The block:

   ```markdown
   ## dev-with-agents agents

   Each agent owns one area and keeps its project knowledge in `.claude/agent-memory/dev-with-agents-<agent>/MEMORY.md`. Call them with the Agent tool; each answers briefly with file references.

   - **Project words and questions:** use the `ask-domain` skill for a word whose meaning depends on this project; it reads the glossary and calls `dev-with-agents:domain` only for what it can't resolve. Call `dev-with-agents:domain` directly for a complex question about the project.
   - **Tests:** run them with the `run-tests` skill (it reads QA's memory). Call `dev-with-agents:qa` to diagnose a failure you can't explain, for context before writing a test, for a coverage check, and for the verdict before a PR or done. QA never fixes code.
   - **Tickets:** ask `dev-with-agents:tickets` what's open, what's blocked and why, and how to create tickets here. It only reads; anyone may change tickets for now.
   - **Docs:** `dev-with-agents:docs` is the only writer of the glossary and the decision records, and fixes the gaps in `.claude/lessons/`. Send it approved terms and decisions; don't write those files yourself.
   - **Gaps between docs and reality:** record each one with `.claude/scripts/record-lesson.sh` (see `--help`); never edit `.claude/lessons/` by hand. Keep working according to what you saw.
   - **One question at a time** to the user, always with a recommended answer.
   - **A system with no guide, or a guide that doesn't fit:** `/dev-with-agents:add-guide <system>`, then re-run `/dev-with-agents:setup`.
- **Something broken:** the `diagnosing-bugs` skill. **Not sure what to run:** `/dev-with-agents:ask-rafi`.
   - **Flow:** `/dev-with-agents:grill-me` → `/dev-with-agents:to-spec` → `/dev-with-agents:to-tickets` → `/dev-with-agents:implement` (with `tdd`, `run-tests`, `code-review`) → the `pr` skill.

   Set up by `/dev-with-agents:setup` on <date>. Re-run it to refresh.
   ```

## 6. Done

Tell the user in a few lines: what each agent now knows, what was set up, which files were written, and what to commit (`.claude/agent-memory/`, `.claude/lessons/`, `.claude/guides/`, `.claude/scripts/`, and the CLAUDE.md change). Suggest a commit; don't commit unless they ask. Mention that re-running `/dev-with-agents:setup` refreshes `## Setup` and keeps what the agents learned.
