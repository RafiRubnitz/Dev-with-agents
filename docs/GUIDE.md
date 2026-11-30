# dev-with-agents: user guide

This page is for deciding whether to use the plugin, and for living with it once you do.
The [README](../README.md) is the reference: install commands, every agent and skill, and the
files it writes.

Version covered: **1.0.0** (2026-11-30).

## What it is, in one paragraph

**Its goal:** less project knowledge that lives only in your head, a clear owner for each part
of the project (knowledge, tests, work), and a setup that gets better the longer you use it.

A Claude Code plugin that turns a feature into a fixed path: **grill** (agree on the words and
the requirements, one question at a time) → **spec** → **tickets** → **implement** (test-first)
→ **review** → **PR**. Along the way four agents each own one area of your project (Domain, QA,
Tickets, Docs) and keep their own memory of how that area works *in this repo*. The memory is
committed to git, so the next session, or the next person, starts from what was already learned
instead of rediscovering it.

## What's in it

| Part | What you get |
|---|---|
| **Setup** (`/dev-with-agents:setup`) | Checks your environment, lets the agents explore the repo, asks only what the code can't answer, and writes each agent's memory. Run once per repo, and again after adding a guide. |
| **Agents** | `domain` (terms, decisions, where things live), `qa` (how tests run and why they fail), `tickets` (what's open and what blocks what; read-only), `docs` (the only writer of the glossary and decision records), and `session-reader` (a helper for self-reflection). |
| **The flow** | `grill-me`, `to-spec`, `to-tickets`, `implement` or `implement-spec`, with `tdd`, `run-tests`, `code-review` and `pr` called inside it. Each step knows which agent to ask. |
| **Router** (`/dev-with-agents:ask-rafi`) | Not sure where to start? It asks about your situation and points you to the right skill, flow or agent. |
| **On-ramp for bugs** (`diagnosing-bugs`) | A tight reproduce loop first (QA knows how failures show here), then hypotheses, fix and regression test. |
| **Self-reflection** (`/dev-with-agents:self-reflection`) | Reads a whole session, including subagents, chunk by chunk, and records what you taught the agent and what it learned from its own actions, one file per learning in `.claude/learnings/`, each with evidence. |
| **add-guide** (`/dev-with-agents:add-guide <system> [docs link]`) | Teaches an agent a system it doesn't know yet (a tracker, a docs place, a knowledge source), or fixes a guide that doesn't fit your setup. Can send the guide back to this repo as a PR. |
| **Helpers** | `handoff`, `wait-what`, `prototype`, `research`, `codebase-design`, `writing-for-agents`. |
| **Guides shipped** | Tickets: GitHub, GitLab, local files. Docs: files in the repo. Domain: files. |

## Pros

The plugin has three goals. Each pro below serves one of them.

### 1. Knowledge that doesn't live only in your head

Without it, what you know about the project (what a term means, how the tests really run, why
a ticket is blocked) is held by you alone and re-explained every session.

- **Knowledge is written down as it's learned.** What an agent finds out about your tests,
  tickets or domain lands in its memory file in the repo, not in a chat that ends.
- **Shared through git.** The memory, lessons and specs are plain Markdown in the repo, so the
  whole team, and every machine, gets the same knowledge and can review changes to it.
- **The grill fixes the words first.** Terms and decisions agreed with you go into the glossary
  and decision records, so the next person doesn't have to ask you.

### 2. Separation of authority: each part of the project managed properly

- **One owner per area.** Domain manages knowledge, QA manages tests, Tickets manages the work,
  and Docs manages the docs. Each keeps its own memory and is the authority on its area.
- **Clear writers.** QA gives test verdicts; Docs is the only writer of the glossary and
  decision records. Fewer contradicting notes.
- **Requirements before code.** QA checks the requirements can be tested before anything is
  built, and every step of the flow knows which owner to ask.
- **Agents find the facts, you decide.** Nothing destructive or opinionated happens without you,
  and you get one question at a time, always with a recommended answer.

### 3. Getting better over time

- **Agents learn per project.** Each agent's `## Learned` section grows as it works, so it gets
  more accurate in your repo the longer you use it.
- **Gaps get recorded and fixed.** When docs and reality disagree, a lesson is written to
  `.claude/lessons/` and Docs fixes it.
- **Self-reflection** captures what you taught and what the agent learned in each session, with
  evidence, as the base for future improvement.
- **`add-guide`** lets you teach an agent a new tracker or docs system yourself, without waiting
  for a plugin release.

## Cons (honest)

- **It costs more tokens than plain Claude Code.** Setup runs several agents in parallel, and
  the flow calls agents at many steps. On a tight subscription limit you will feel it.
- **It's slower for small things.** A grill, a spec and tickets are overhead you don't want for
  a one-line fix.
- **No measured proof it beats plain Claude Code.** An evaluation was designed but stopped; the
  benefit is a design bet, not a measured result.
- **Claude Code only.** Agents with project memory don't load on claude.ai or other surfaces.
- **Environment requirements.** Auto memory must be on (without it agents silently get no
  memory), and subagents must be able to call each other (spawn depth 2 or more). Some cloud
  Claude Code sessions set depth 1, where agents can't consult each other. Setup checks this and
  tells you.
- **Nothing is enforced.** "Only QA gives verdicts" and "only Docs writes the glossary" are
  conventions the skills follow, not hooks. Any session can still do anything.
- **Few guides yet.** No Jira, Linear, Notion or Confluence guide ships. You can write one with
  `add-guide`, but that's your time.
- **Self-reflection collects but doesn't apply.** Learnings are recorded as data only; nothing
  reads them back into the agents yet.
- **Transcripts are local and expire.** Self-reflection can only read sessions from the machine
  they ran on, and Claude Code deletes them after `cleanupPeriodDays` (30 days by default).
- **Repo footprint.** It adds `.claude/agent-memory/`, `.claude/lessons/`, `.claude/learnings/`,
  `docs/specs/` and a block in `CLAUDE.md`. Review what agents write before committing, as you
  would any file.

## When to use it

- A project you'll work on for weeks or months, where knowledge piling up pays back.
- Features big enough to deserve requirements and tickets: several files, a few days' work,
  or anything where "what exactly do we mean" is a real question.
- A team, or you across machines, sharing one repo, where shared agent memory saves
  re-explaining.
- Repos with real tests, where QA's knowledge of how to run them and read failures matters.
- Hard bugs, through `diagnosing-bugs`.
- When you want to look back at a long session and keep what was learned (`self-reflection`).

## When not to use it

- Quick fixes, one-off scripts, throwaway prototypes. Plain Claude Code is faster and cheaper.
- When you're close to your usage limit.
- Outside Claude Code, or where you can't turn on auto memory or raise the subagent depth.
- When your team doesn't want agent-written files committed to the repo.
- When your tracker or docs live in a system with no guide, and you don't want to write one.

## Install, update, uninstall

```bash
/plugin marketplace add RafiRubnitz/dev-with-agents
/plugin install dev-with-agents@rafi-rubnitz
```

Then in each repo: `/dev-with-agents:setup`. It checks the requirements and tells you what to fix.

- **Update:** third-party marketplaces don't auto-update by default. Turn it on in `/plugin` →
  Marketplaces → `rafi-rubnitz`, or run `/plugin marketplace update rafi-rubnitz`.
- **Uninstall:** `/plugin uninstall dev-with-agents@rafi-rubnitz`. Files setup wrote in your repo
  stay; delete them by hand if you want.

## A typical day

1. Not sure what to do? `/dev-with-agents:ask-rafi`.
2. New feature: `/dev-with-agents:grill-me` → `docs/specs/<feature>/requirements.md`.
3. `/dev-with-agents:to-spec`, then `/dev-with-agents:to-tickets`.
4. `/dev-with-agents:implement` one ticket at a time, or `/dev-with-agents:implement-spec` for
   all of them in one run.
5. End of a long session: `/dev-with-agents:self-reflection`.
6. Met a system the agents don't know: `/dev-with-agents:add-guide <system>`, then re-run setup.

## Known limits of 1.0.0

- Tested end to end **headless only** (`claude -p`) on a sample repo. Interactive use hasn't
  been tested the same way.
- The GitHub tickets guide hasn't been tried against **real GitHub Issues** yet, and the
  `add-guide` PR step hasn't run for real.
- Script tests cover the scripts (`node --test tests/*.test.mjs`), not the agents' judgment.

## Planned

- **Docs guides for Notion and Confluence.**
- **Domain knowledge-source guides,** such as a code graph or a search index, so Domain can use
  more than files.
- **More of Matt Pocock's skills,** such as `triage`.
- **Listing in Anthropic's plugin directory,** after Rafi uses the plugin himself for a week or
  two.

Ideas for later, not scheduled: letting self-reflection's learnings flow back into agent
memory, enforcing ownership with hooks (only QA gives verdicts, only Tickets changes tickets),
and storing agent memory outside the repo for teams that won't commit it.

Not planned: a head-to-head comparison against plain Claude Code. It was started and stopped.
