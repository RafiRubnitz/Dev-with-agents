---
name: tdd
description: "Test-driven development: the red-green loop at agreed seams, with test context from the QA agent and test runs through run-tests. Use when building features or fixing bugs test-first, when the user mentions red-green-refactor, or wants integration tests."
---

<!-- Adapted from Matt Pocock's tdd (MIT, github.com/mattpocock/skills): runs tests through run-tests and asks QA for context and diagnosis. -->

# Test-driven development

TDD is the red → green loop. This skill is the reference that makes the loop produce tests worth keeping: what a good test is, where tests go, the anti-patterns, and the rules of the loop. Every section applies on every cycle.

Use the glossary's vocabulary in test names and interfaces (`ask-domain` for unclear words), and respect ADRs in the area you touch.

## Who does what

- **You write the tests and the code.** QA never writes tests or fixes code.
- **Before writing a test, ask `dev-with-agents:qa` for context**, once per module: "Which tests already cover <module>, which similar tests elsewhere are worth copying, and what should I know about them?" Copy the prior art's helpers and fixtures instead of inventing new ones.
- **Run tests through the `run-tests` skill**, narrowest first: the one test, then its file. It knows how tests run here.
- **A failure you can't explain from the output** (not the expected red of a new test) goes to `dev-with-agents:qa` for diagnosis. You fix it.

## What a good test is

Tests verify behaviour through public interfaces, not implementation details. Code can change entirely; tests shouldn't. A good test reads like a specification: "user can checkout with valid cart" says what capability exists, and survives refactors because it doesn't care about internal structure.

See [tests.md](tests.md) for examples and [mocking.md](mocking.md) for mocking guidelines.

## Seams: where tests go

A **seam** is the public boundary you test at: the interface where you observe behaviour without reaching inside. Tests live at seams, never against internals.

**Test only at agreed seams.** If the spec already agreed the seams, use them. Otherwise, before writing any test, propose the seams and confirm them with the user in one question, with a one-line note per seam on what it catches and what it misses. No test is written at an unconfirmed seam.

When the shape of that interface is itself in question (how deep the module is, where the seam belongs, what the interface should expose), call the Skill tool with `codebase-design` for the vocabulary. It is a reference to consult, not a session to run.

The requirements' `[test, required]` points (in `docs/specs/<feature>/requirements.md` and the ticket's "a test checks that ..." criteria) must each end up with a test.

## Anti-patterns

- **Implementation-coupled:** mocks internal collaborators, tests private methods, or verifies through a side channel (querying the database instead of using the interface). The tell: the test breaks on a refactor when behaviour hasn't changed.
- **Tautological:** the assertion recomputes the expected value the way the code does (`expect(add(a, b)).toBe(a + b)`), so it passes by construction. Expected values come from an independent source: a known-good literal, a worked example, the spec.
- **Horizontal slicing:** all tests first, then all code. Bulk tests verify imagined behaviour. Work in vertical slices: one test, one implementation, repeat, each test a tracer bullet that responds to what the last cycle taught you.

## Rules of the loop

- **Red before green.** Write the failing test, run it through `run-tests`, and see it fail for the right reason. Then write only enough code to pass it.
- **One slice at a time.** One seam, one test, one minimal implementation per cycle.
- **Refactoring is not part of the loop.** It belongs to the review stage (the `code-review` skill).
