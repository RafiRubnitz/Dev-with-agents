---
name: implement
description: "Implement a piece of work from a spec or a ticket: test-first at the agreed seams, tests through run-tests, a QA verdict and a code review before it's done."
disable-model-invocation: true
---

<!-- Adapted from Matt Pocock's implement (MIT, github.com/mattpocock/skills): reads tickets through our Tickets agent, runs tests through run-tests, and asks QA for the verdict. -->

# Implement

Implement the work the user describes in a spec or ticket.

1. **Get the ticket.** If the user passes a ticket reference, ask `dev-with-agents:tickets` for it (its body, comments, and whether anything still blocks it). State its title before starting. If a blocker is still open, tell the user and ask whether to go ahead (recommended: no). If the reference is ambiguous, ask.
2. **Read around it.** Read the spec and `docs/specs/<feature>/requirements.md` if they exist. Note the ticket's "a test checks that ..." criteria: those tests are yours to write.
3. **Build test-first.** Call the Skill tool with `tdd`, at the seams the spec agreed. Before writing a test, `tdd` asks QA for context.
4. **Run tests** through the `run-tests` skill: single files often, the whole suite once at the end. Run typechecking regularly if the project has it. A failure you can't explain goes to `dev-with-agents:qa` for diagnosis; you fix it.
5. **Get the verdict.** When the work is done, call `dev-with-agents:qa` and ask for its verdict on this ticket. On FAIL, fix and ask again.
6. **Review.** Call the Skill tool with `code-review`.
7. **Commit** to the current branch. If that is the default branch (`main`, `master`, or what `git symbolic-ref refs/remotes/origin/HEAD` names), first create a branch named after the ticket (`git switch -c <ticket-slug>`) and commit there, so the work can go up as a PR without rewriting history. Tell the user what's done, QA's verdict, and the manual checks from the requirements that are still to do. Suggest the `pr` skill for the PR body.

You may change the ticket's status yourself (anyone may, for now), following how the Tickets agent said this project does it.
