# Changelog

## 1.0.0 (2026-11-30)

First public release.

- **Setup:** checks the environment and builds per-project memory for four agents: Domain, QA, Tickets and Docs.
- **Flow:** grill-me → to-spec → to-tickets → implement / implement-spec, with tdd, run-tests, code-review and pr. Every step knows when to call which agent.
- **On-ramps:** diagnosing-bugs, and the ask-rafi router.
- **Helpers:** handoff, wait-what, prototype, research, codebase-design and writing-for-agents.
- **Self-reflection:** records what the user taught and what the agent learned, one file per learning in `.claude/learnings/`.
- **add-guide:** adds a guide for a new tracker, docs place or knowledge source.
- **Guides:** GitHub, GitLab and local tickets, repo docs, and files as a knowledge source.
- **Tests:** `node --test tests/*.test.mjs` covers the scripts. Every skill and agent was also run end to end, headless, on a sample repo.
