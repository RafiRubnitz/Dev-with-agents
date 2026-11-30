# dev-with-agents

A Claude Code plugin for Rafi's development method. It keeps the shape of
[Matt Pocock's skills](https://github.com/mattpocock/skills), but its setup
doesn't write config files: it fills in **per-project memory for agents**, and
each agent owns one area and works out for itself how that area works in your project.

New here? Read the [user guide](docs/GUIDE.md): pros and cons, when to use it and when not,
known limits and what's planned.

## Install

```bash
/plugin marketplace add RafiRubnitz/dev-with-agents
/plugin install dev-with-agents@rafi-rubnitz
```

Then, in each repo: `/dev-with-agents:setup`.

**Updates:** Claude Code doesn't auto-update third-party marketplaces by default. Turn it on in
`/plugin` → Marketplaces → `rafi-rubnitz`, or run `/plugin marketplace update rafi-rubnitz`.
Users get a new version only when `version` in `.claude-plugin/plugin.json` changes.

**Requirements:**

- Claude Code (agents with `memory: project` are Claude Code only; they don't load on claude.ai).
- Auto memory on. Without it the agents get no memory at all.
- Subagent spawn depth 2 or more (`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`; the default is 3), so agents can call each other.
- Node 20+ and bash, for the scripts (`self-reflection` chunks transcripts with Node).
- For `self-reflection` on older sessions: raise `cleanupPeriodDays` (default 30 days).

`/dev-with-agents:setup` checks all of these and tells you what's missing.

**Uninstall:** `/plugin uninstall dev-with-agents@rafi-rubnitz`. What setup wrote in your repo
(agent memory, lessons, learnings, the `CLAUDE.md` block) stays; delete it by hand if you want.

For development, from a clone: `claude --plugin-dir /path/to/dev-with-agents`.

## Agents

| Agent | Owns | Model |
|---|---|---|
| `domain` | What the project is: its terms, decisions, where things live and why. Read-only; drafts glossary entries for the user to approve. | inherit |
| `qa` | Tests: how they run, where failures show, why they fail. The authority on test verdicts. Never fixes code or writes tests. | sonnet |
| `tickets` | Where tickets live, what's open, what blocks what, and why. Reads live from the tracker; changes nothing. | sonnet |
| `session-reader` | Reads one chunk of a session transcript for self-reflection and returns its learnings with evidence. Writes nothing. | sonnet |
| `docs` | How docs are organized. The only writer of the glossary and decision records. Fixes the gaps in `.claude/lessons/`, asking Domain (then you) when it's unclear whether the doc or the code is right. | sonnet |

Each agent has `memory: project`. Its memory, `.claude/agent-memory/dev-with-agents-<agent>/MEMORY.md`,
has two parts: `## Setup`, written only by the setup, and `## Learned`, written only by the agent.

## Skills

| Skill | Invoked by | What it does |
|---|---|---|
| `/dev-with-agents:setup` | you | Checks the environment, lets the four agents explore in parallel, asks only what the code can't answer, sets up a ticket system or docs if you want, and writes each agent's memory. |
| `/dev-with-agents:grill-me` | you | Step 1, the words (through `ask-domain`); step 2, goal, expectations and what must not happen; then the rest of the design. One question at a time. Ends with `docs/specs/<feature>/requirements.md`, checked for test coverage by QA. |
| `/dev-with-agents:to-spec` | you | Requirements and conversation → a spec, published where Tickets says. |
| `/dev-with-agents:to-tickets` | you | Spec → tracer-bullet tickets with blocking edges; required tests become acceptance criteria. |
| `/dev-with-agents:implement` | you | Ticket → code, test-first, with QA's verdict and a code review. |
| `/dev-with-agents:implement-spec` | you | A whole spec in one run: implementer subagents across the ticket frontier, one integration branch. |
| `/dev-with-agents:self-reflection` | you | Goes over a whole session (main and subagent transcripts), chunk by chunk, and records what you taught and what the agent learned from its actions, one file per learning in `.claude/learnings/`. Data only for now. |
| `/dev-with-agents:add-guide` | you | A guide for a system an agent works with (Jira, Notion, a code-search source), or a fix to one that doesn't fit: from the system's docs and your answers, in the agent's template. Project-specific facts go to the agent's memory, not the guide. Saved in `.claude/guides/`; optionally sent to this repo as a PR. |
| `/dev-with-agents:ask-rafi` | you | The router: which skill, flow or agent fits your situation. |
| `diagnosing-bugs` | model | Hard bugs: a tight red loop first (QA says how failures reproduce here), then hypotheses, fix, regression test. |
| `ask-domain` | model | Glossary and Domain's memory first; only unresolved words go to the Domain agent. |
| `run-tests` | model | Runs tests the way QA's memory says, on the caller's model. |
| `tdd` | model | Red-green at agreed seams, with test context from QA. |
| `code-review` | model | Standards and Spec reviews in parallel, plus QA's verdict. |
| `pr` | model | A PR body, with QA's verdict as evidence. |

Helpers, copied from Matt with small hooks into the agents: `/dev-with-agents:handoff`,
`/dev-with-agents:wait-what`, `prototype`, `research`, `codebase-design`, `writing-for-agents`.

Two rules hold everywhere: **one question at a time**, always with a recommended answer, and
**agents find the facts, you decide**. Nothing is enforced with hooks yet; who may run tests or
change tickets is a convention.

## Guides

Each agent has a guide per system it works with, in `guides/<agent>/`: how the system works in
general. The memory holds how *your* project uses it, and which guides to load.

- `guides/domain/`: `files`
- `guides/tickets/`: `github`, `gitlab`, `local`
- `guides/docs/`: `repo-files` (with `GLOSSARY-FORMAT.md`, `ADR-FORMAT.md`)

To add one, run `/dev-with-agents:add-guide <system> [docs link]` in your project. It reads the
system's docs, tries its read commands, asks one question at a time about the rest, and writes
the guide in the agent's `TEMPLATE.md` shape, checked by `scripts/check-guides.sh`. Facts that hold
only for your project go to the agent's memory instead. It can then send the guide here as a PR,
after `scripts/check-guide-leaks.sh` looks for project details left in it. By hand: copy the
agent's `TEMPLATE.md`, fill every section, and run `scripts/check-guides.sh`. A project can override a
guide with `.claude/guides/<agent>/<system>.md`. A mistake in a plugin guide is fixed with `add-guide` too: it writes a project override and can
send the fix as a PR. Agents that spot one tell you and keep working by what they see.

## What it writes in your repo

```
.claude/agent-memory/dev-with-agents-<agent>/MEMORY.md   # one per agent
.claude/scripts/record-lesson.sh                         # copied from the plugin
.claude/lessons/                                         # one file per gap between docs and reality
.claude/learnings/                                       # one file per learning, from self-reflection
.claude/guides/<agent>/<system>.md                       # your own guides, from add-guide
docs/specs/<feature>/requirements.md                     # from each grill
CLAUDE.md                                                # a "## dev-with-agents agents" block
```

Commit all of it, so the knowledge is shared.

## Tests

The plugin's scripts have tests, with no dependencies beyond Node 20+ and bash:

```bash
node --test tests/*.test.mjs
```

## Credits

The structure, and the adapted `to-spec`, `to-tickets`, `implement`, `implement-spec`, `tdd`, `code-review`, `pr`, `diagnosing-bugs`, `ask-rafi` (from `ask-matt`), the helpers,
the grill's design-tree method, the ticket guides and the glossary/ADR formats, come from
[Matt Pocock's skills](https://github.com/mattpocock/skills) (MIT). The `pr` skill's Summary
visuals come from Dex Horthy's `show-me` (see `skills/pr/CREDITS.md`).
