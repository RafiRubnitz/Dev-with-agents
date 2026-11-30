---
name: research
description: Investigate a question against high-trust primary sources and capture the findings as a Markdown file in the repo. Use when the user wants a topic researched, docs or API facts gathered, or reading legwork delegated to a background agent.
---

<!-- From Matt Pocock's research skill (MIT, github.com/mattpocock/skills), adapted to call our agents. -->

Spin up a **background agent** to do the research, so you keep working while it reads. Start it with a fresh context window.

Its job:

0. If the question is about this project itself (why something is the way it is, where it lives), ask the `dev-with-agents:domain` agent first; research is for outside sources.
1. Investigate the question against **primary sources** (official docs, source code, specs, first-party APIs), not a secondary write-up of them. Follow every claim back to the source that owns it.
2. Write the findings to a single Markdown file, citing each claim's source.
3. Save it where the repo already keeps such notes: the Docs agent's memory (`.claude/agent-memory/dev-with-agents-docs/MEMORY.md`) says where docs of each kind belong. Match the existing convention, and if there is none, put it somewhere sensible and say where.
