# dev-with-agents

A Claude Code plugin for Rafi's development method. It keeps the shape of
[Matt Pocock's skills](https://github.com/mattpocock/skills), but its setup
doesn't write config files: it fills in **per-project memory for agents**, and
each agent owns one area.

## What's in v0.1 (first slice)

| Piece | What it does |
|---|---|
| `/dev-with-agents:setup` | Checks the environment (auto memory on, subagent depth ≥ 2, agent memory and lessons go to git), lets the QA agent explore and run the tests once, asks only what the code can't answer (one question at a time), then writes the QA agent's memory, the gap script and a block in `CLAUDE.md`. |
| `dev-with-agents:qa` agent | Sonnet, `memory: project`. The authority on tests: diagnoses failures, gives context before writing a test, checks coverage, gives the verdict before a PR. Never fixes code. |
| `run-tests` skill | Runs tests the way QA's memory says, on the caller's model. Hands over to QA when a failure isn't obvious. |
| `scripts/record-lesson.sh` | The only way to record a gap between docs and reality, into `.claude/lessons/`. Refuses a record without evidence. |

Coming next: the Domain, Tickets and Docs agents, `ask-domain`, the grill flow,
and the Matt skills adapted to call these agents. No hooks or enforcement yet.

## Install

```bash
# from a clone
claude --plugin-dir /path/to/dev-with-agents

# or as a marketplace
/plugin marketplace add RafiRubnitz/dev-with-agents
/plugin install dev-with-agents@rafi-rubnitz
```

Then, in each repo: `/dev-with-agents:setup`.

## What it writes in your repo

```
.claude/agent-memory/dev-with-agents-qa/MEMORY.md   # ## Setup (setup-owned) + ## Learned (agent-owned)
.claude/scripts/record-lesson.sh                # copied from the plugin
.claude/lessons/                                # one file per gap
CLAUDE.md                                       # a "## dev-with-agents agents" block
```

Commit all of it, so the knowledge is shared.
