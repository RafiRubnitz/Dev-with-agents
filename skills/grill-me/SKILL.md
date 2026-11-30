---
name: grill-me
description: "Interview the user about a development request until it is fully understood: first what their words mean in this project, then what they want and what must not happen, then the rest of the design, one question at a time. Ends with docs/specs/<feature>/requirements.md, checked against existing tests."
disable-model-invocation: true
---

# Grill me

A relentless interview about a development request, built on Matt Pocock's `grilling` skill (MIT, github.com/mattpocock/skills), with two fixed steps in front and a requirements file at the end.

**Finding facts is your job; deciding is the user's.** Never ask the user for something you can look up. Use the agents for facts:

| Fact you need | Ask |
|---|---|
| What a project word means | the `ask-domain` skill (it calls `dev-with-agents:domain` only when needed) |
| How something in the project works, why it is that way | `dev-with-agents:domain` |
| How tests run, what already covers a module | `dev-with-agents:qa` |
| What tickets exist, what blocks what | `dev-with-agents:tickets` |

**One question at a time, no exceptions.** Every question comes alone, with your recommended answer, worded so "yes" accepts it. Never a numbered round, never a table to fill in. A person's context struggles with parallel questions. When there are many similar points, ask the most important first, and tell the user they can say "the rest by your recommendation" at any point.

## Step 1: understand the words

1. From the user's request, pull out the words whose meaning depends on this project: project concepts, names of modules and components, the project's jargon (the `ask-domain` skill lists the three kinds).
2. Run the `ask-domain` skill with all of them. It checks the glossary and Domain's memory, and sends only what's left to the Domain agent, in one call.
3. A word Domain didn't understand, or that has several meanings, goes to the user as a question. Don't guess.
4. When the user explains a word, `ask-domain` says where it goes: a definition goes to the glossary (Domain or you draft it, the user approves, the Docs agent writes it later in this skill), and how-to-find-it goes to Domain's memory.

The step ends when every key word is understood, from Domain or from the user.

## Step 2: what they want to happen, and what must not

Ask what the user expects from the work, not how to build it. Three things, one question at a time. For each, **you guess first** from the request and what you know, and the user confirms or corrects:

1. **Goal:** why do this at all, what problem it solves.
2. **Expectations:** what should happen when it works, and how we know it succeeded.
3. **Must not happen:** what must not break, change or be deleted on the way.

Each of these can take more than one question. Keep going until each is clear.

## Step 3: the rest of the design

Now grill the rest, as Matt's `grilling` does, but one question at a time:

- Map the request as a **design tree**: each decision branches into the decisions that hang off it.
- The **frontier** is the decisions whose prerequisites are settled. Pick the most important question on the frontier, ask it, wait for the answer, recompute the frontier, ask the next.
- A question that needs a fact goes to an agent first (table above). Don't block on it: ask another frontier question while the agent works.
- Done when the frontier is empty: every branch visited, nothing silently assumed. Confirm with the user that you've reached a shared understanding before writing anything.

## Step 4: from the grill to the requirements file

1. Pick a short feature slug and write `docs/specs/<feature>/requirements.md`:

   ```markdown
   # <Feature title>

   _From the grill on <date>. Points marked **test** get a test; **manual** get checked by hand at the end._

   ## Goal
   - <why, what problem>

   ## Expectations
   - [test] <observable behaviour when it works>
   - [manual] <something no test can check, e.g. "the new screen feels consistent with the rest">

   ## Must not happen
   - [test] <what must not break, change or be deleted>

   ## Decisions
   - <small decisions from step 3; the big ones also go to the Docs agent below>
   ```

2. **Mark each point** `[test]` if a test can check it, `[manual]` if not. You mark; the user sees the marks in the file and can change them. QA doesn't decide this, because it knows how to run tests, not what matters to the user.
3. **Coverage check:** send all `[test]` points to `dev-with-agents:qa` in one call and ask, for each, whether existing tests already cover it. Write the answer next to each point: `(covered: test/foo.test.ts:42)` or `(no coverage)`.
4. **Points with no coverage:** the user decides, one point at a time, starting with the most important, each with your recommendation: "Do we want a test for <point>? (recommended: yes, because ...)". The user can say "the rest by your recommendation".
   - **Yes:** mark it `[test, required]`. It becomes part of the development ticket. Whoever writes the code writes the test; QA gives them context.
   - **No:** mark it `[manual]`, so someone checks it at the end. It doesn't disappear just because it has no test.
5. Show the user the final file.

## Step 5: hand the knowledge to the Docs agent

Call `dev-with-agents:docs` once with:

- The glossary entries the user approved in step 1.
- The decisions from step 3 that are **hard to reverse, or would look like a mistake in six months without the reason**. Small decisions stay in `requirements.md`.

Tell the user in one line what the Docs agent wrote.

## Next

Suggest `/dev-with-agents:to-spec` to turn this into a spec, or `/dev-with-agents:to-tickets` if the work is small enough to go straight to tickets.
