---
name: implement-spec
description: "Implement a whole spec in one run: read its tickets as a task graph, run implementer subagents across the ready frontier in parallel, and land everything on one integration branch, with QA's verdict and a code review at the end."
disable-model-invocation: true
---

<!-- Adapted from Matt Pocock's implement-spec (MIT, github.com/mattpocock/skills): reads the task graph through our Tickets agent, and builds each ticket with tdd, run-tests and QA. -->

# Implement spec

You have a spec with tickets that describe how to implement it. The goal is the entire spec implemented on a single **integration branch**, with every ticket resolved the way this project closes work.

The tickets are not a list of steps. They are a **task graph** with blocking edges, so there is always a **frontier** of tickets ready to grab.

Start every subagent with a fresh context window. Talk to subagents sparsely, through **context pointers** (paths to the spec, `docs/specs/<feature>/requirements.md`, ticket references, notes, commits), not by restating them.

**Depth.** Implementer subagents call QA themselves (through `tdd`), so they need `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` of 2 or more. If it is lower, tell the user once, and have implementers run tests through `run-tests` only, while you call QA from the main session for diagnoses and the verdict.

## Steps

1. **Read the task graph.** Ask `dev-with-agents:tickets`: "List the tickets of <spec>, with each one's status and open blockers, and say how this project marks a ticket in progress and done." Read the spec and the requirements file.

2. **(optional) Explore once.** Use an exploration subagent for what the tickets need: relevant code, external docs. It saves its notes as Markdown outside the repo, where every later subagent can read them, so implementers spend their context on implementing. For project questions, it asks `dev-with-agents:domain`.

3. **Create the integration branch.** If this project closes work through PRs (the Tickets agent's answer says so), or the user asks for one, open a draft PR after the first merge in step 5, marked as closing the spec and its tickets.

4. **One fresh implementer subagent per frontier ticket**, run in the background where possible, each in its own worktree on its own branch. Each implementer:
   - confirms its worktree is based on the integration branch, and resets onto it if not;
   - calls the Skill tool with `tdd` to build the ticket (which asks QA for test context and runs tests through `run-tests`), and writes a test for every "a test checks that ..." criterion;
   - merges the integration branch tip into its own branch before reporting done;
   - reports back in a few lines: what it built, the test command and counts, anything it couldn't do.

5. **Merge** each finished implementer's work to the integration branch with a **merger subagent**. Mark the ticket done the way the Tickets agent said (anyone may change tickets for now).

6. **Refill the frontier.** When a merge unblocks tickets, start implementers for them.

7. **Verdict and review.** When every ticket is merged, call `dev-with-agents:qa` for its verdict on the integration branch. On FAIL, give the diagnosis to one fresh implementer to fix. Then call the Skill tool with `code-review` on the integration branch, and fix everything it raises in a single fresh implementer subagent. Ask QA for the verdict again after the fixes.

8. **Finish.** If a draft PR exists, write its body with the `pr` skill and mark it ready for review. Otherwise resolve each ticket the way this project closes work, and report the integration branch. List the requirements' `[manual]` checks that are still to do by hand.

9. **Clean up** all implementer worktrees.
