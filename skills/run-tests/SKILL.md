---
name: run-tests
description: "Run this project's tests the way the QA agent learned they run here: the whole suite, one file, or one test. Use it whenever you need to run tests, during TDD, after a change, or before a PR. On a failure it tells you when to hand over to the QA agent for diagnosis."
---

# Run tests

Anyone may run tests through this skill. It runs on your own model, so it is the cheap way. The QA agent is the authority on how tests run here, and this skill reads what QA knows.

## What QA knows about this project

!`cat "$(git rev-parse --show-toplevel 2>/dev/null || pwd)/.claude/agent-memory/dev-with-agents-qa/MEMORY.md" 2>/dev/null || echo "NO_QA_MEMORY"`

## Steps

1. **Pick the command.** Use the memory above: "Run all", "Run one file" or "Run one test", whichever fits what you need. Check its "Needs" line and make sure those are in place first (a service running, an env var set). Apply anything under `## Learned`; it beats `## Setup` where they differ.
   - If the memory says `NO_QA_MEMORY` or has no command, find the command in `package.json`, `pyproject.toml`, `Makefile` and so on, and tell the user once that `/dev-with-agents:setup` hasn't run here yet.
2. **Run it** with Bash. Prefer the narrowest run that answers your question (one test, then the file, then the suite). Don't run the whole suite again if nothing changed since it last passed.
3. **Report** the command and the counts (passed, failed, skipped) in one line.

## When something fails

- **The failure is clear from the output** (an assertion you just broke, a typo, a missing import): fix it yourself if you wrote the code, and run the narrow test again.
- **It isn't clear,** or it fails in code you didn't touch, or it passes and fails at random, or it only fails in CI: call the QA agent (`dev-with-agents:qa`) with the Agent tool. Give it the command you ran, the failing output (trimmed to the relevant part), and what you changed. QA returns a diagnosis with file and line. It does not fix code: the fix stays with you.
- **The command itself is wrong** (not found, wrong directory, a step the memory doesn't mention): get it working, then record the gap with `.claude/scripts/record-lesson.sh` (see `--help`), and tell the user in one line. Don't edit QA's memory yourself; QA updates its `## Learned` section the next time it is called.

## Before a PR or marking a ticket done

Running the tests yourself is fine for your own feedback. The verdict that a ticket's tests pass belongs to QA: call `dev-with-agents:qa` and ask for its verdict. Nothing enforces this today; it is the agreed way to work.
