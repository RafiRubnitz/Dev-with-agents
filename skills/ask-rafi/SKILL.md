---
name: ask-rafi
description: "Ask which skill, flow or agent fits your situation. A router over everything in the dev-with-agents plugin: when to run each skill, and when and how to call each agent."
disable-model-invocation: true
---

<!-- Adapted from Matt Pocock's ask-matt (MIT, github.com/mattpocock/skills): maps our flow and our agents. -->

# Ask Rafi

You don't remember every skill and agent, so ask.

Before saying what a skill does or recommending a step be skipped, read that skill's SKILL.md (or the agent's file): the summaries here are for orientation only. Answer the user's situation in a few lines: the next step, and why. If the situation is unclear, ask one question with your recommended answer.

## Precondition

**`/dev-with-agents:setup`**, once per repo, before anything else. It checks the environment (auto memory on, subagent depth 2 or more, agent memory going to git), lets the four agents learn the project, and writes their memory. Re-run it to refresh after big changes. If `.claude/agent-memory/dev-with-agents-*/MEMORY.md` doesn't exist, this is the answer to every question.

## The agents: who owns what

Each agent owns the knowledge of one area and the verdict on it, not every action in it. Call them with the Agent tool. Each answers briefly with references.

| Agent | Call it when | It never |
|---|---|---|
| `dev-with-agents:domain` | A project word, a complex question about the project, "was this deliberate?", a gap check from Docs. Usually reached through `ask-domain`. | writes the glossary or docs |
| `dev-with-agents:qa` | A failure you can't explain, context before writing a test, a coverage check, the verdict before a PR or done, or to remember something about testing. For just running tests, use `run-tests`. | fixes code or writes tests |
| `dev-with-agents:tickets` | What's open, what blocks what and why, and how to create tickets or a spec here. | changes tickets (anyone may, for now) |
| `dev-with-agents:docs` | Approved glossary terms and big decisions after a grill, adding or moving a doc, going over `.claude/lessons/`. | changes code |

Two rules hold everywhere: **one question at a time** to the user, always with a recommended answer; and **gaps between docs and reality** go through `.claude/scripts/record-lesson.sh`, never by hand.

## The main flow: idea → ship

1. **`/dev-with-agents:grill-me`** sharpens the request by interview. Step 1 makes sure every project word is understood (`ask-domain`, then Domain, then you). Step 2 settles the goal, the expectations and what must not happen. Then the rest of the design, one question at a time. It ends with `docs/specs/<feature>/requirements.md`, each point marked test or manual and checked for coverage by QA, and hands approved terms and big decisions to Docs.
2. **Branch: can every question be settled in conversation?** If one needs a runnable answer (state, business logic, a UI you have to see), detour through a prototype, bridged by **`/dev-with-agents:handoff`** both ways: hand off, open a fresh session, **`prototype`** to answer the question with throwaway code, hand back what you learned.
3. **Branch: is this a multi-session build?**
   - **Yes** → **`/dev-with-agents:to-spec`** (requirements and conversation into a spec, published where Tickets says), then **`/dev-with-agents:to-tickets`** (tracer-bullet tickets with blocking edges; required tests become acceptance criteria). Then either:
     - **`/dev-with-agents:implement`** per ticket, clearing context between tickets. Each ticket is self-contained.
     - **`/dev-with-agents:implement-spec`** for the whole spec in one run: implementer subagents across the ready frontier, on one integration branch.
   - **No** → **`/dev-with-agents:implement`** right here, in the same context window.

   Either way, code is built with **`tdd`** (one red-green slice at a time, test context from QA, runs through `run-tests`) and closed with **`code-review`** (Standards and Spec, plus QA's verdict). When the work goes up as a pull request, the **`pr`** skill shapes the body with QA's verdict as evidence.

4. **`/dev-with-agents:self-reflection`** closes the loop, at the end of a task. It goes over the whole session (the transcript keeps everything, even after a compact), chunk by chunk with a fresh reader per chunk, and records what you taught and what the agent learned from its actions, one file per learning in `.claude/learnings/`. For now it only collects data; nothing reads the learnings yet. To change an agent's behaviour now, tell the owning agent directly (for example, ask QA to remember a flaky test).

### Context hygiene

Keep steps 1 to 3 in **one unbroken context window** (don't compact or clear until after `to-tickets`), so the grill, the spec and the tickets build on the same thinking. Each `implement` then starts fresh, from the ticket. The agents' memory carries project knowledge across sessions, so a fresh session doesn't start from zero.

The limit is the **smart zone**: the window (about 150k tokens) in which the model still reasons sharply. If a session gets near it before `to-tickets`, compact at the nearest phase boundary instead of pushing on degraded (see Phase boundaries).

## On-ramps

- **Something's broken** → **`diagnosing-bugs`**. For the hard ones: the bug that resists a first look, the flake, the regression between two known-good states. It asks QA how failures are reproduced here, refuses to theorise until it has one command that goes red on this bug, then fixes with a regression test and hands what it learned to QA and to the lessons.
- **"What should I work on next?"** → ask `dev-with-agents:tickets` for the frontier: open tickets with no open blockers and no assignee.
- **An agent says a system has no guide, or its guide doesn't fit** → **`/dev-with-agents:add-guide <system>`**, then re-run setup so the agent loads it. It can also send the guide to the plugin as a PR.
- **Docs feel wrong** → ask `dev-with-agents:docs` to go over open lessons. When it can't tell whether the doc or the code is right, it asks Domain, then you.

## Vocabulary underneath

- **`ask-domain`**: what a project word means, cheaply. Glossary and Domain's memory first; only the rest goes to Domain, in one call.
- **`codebase-design`**: the deep-module vocabulary (module, interface, depth, seam, adapter, leverage, locality) for designing a module's shape. `tdd` leans on it.

## Phase boundaries

At the boundary between two phases of work you have five options: **continue**, **`/clear`**, **`/dev-with-agents:handoff`**, a **subagent**, or **`/compact`**. Read [PHASE-BOUNDARIES.md](PHASE-BOUNDARIES.md) for the ordered tree. Decide **at** a boundary; mid-phase, continue or split the rest into subagents.

## Standalone

- **`research`**: delegate reading legwork to a background agent against primary sources; it leaves a cited Markdown file where Docs says such notes go. Questions about this project go to Domain instead.
- **`prototype`**: throwaway code that answers one design question (logic or UI).
- **`/dev-with-agents:wait-what`**: the last message didn't land; re-pitch it plainly, in the glossary's words.
- **`/dev-with-agents:handoff`**: a portable summary for a new harness, a new directory, a colleague, or a side task.
- **`writing-for-agents`**: the reference for writing skills, agent files, guides and CLAUDE.md. Use it when adding a guide or changing a skill in this plugin.
