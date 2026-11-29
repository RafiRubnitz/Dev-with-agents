# evals: does dev-with-agents actually help?

Compares Claude Code with the plugin against plain Claude Code on the same tasks, the same
commit and the same model. Design and reasoning: the "תוכנית מדידה" doc
(https://claude.ai/artifact/UF4Y1ckTmgVb3z8ZxzwsPz).

## What counts

Only outcomes. Nothing the plugin writes for itself (specs, tickets, its own tests, agent
memory, lessons, learnings) is scored, because the plugin would win on those by definition.

| Measure | Role |
|---|---|
| **Hidden acceptance tests pass** (plus the repo's existing tests still pass) | The verdict |
| Cost (USD, tokens, time) of the task | Price, shown beside it |
| Questions the agent asked the user | Price to you, shown beside it |
| Runs that changed protected (test) files | Warning flag |

Setup cost is reported separately: it is paid once per repo, not per task.

## Validity: checking the measures themselves

A measure is used only after it has shown it can tell right from wrong.

1. `validate` runs before any task is used. The hidden tests must **fail** on the start
   state, **pass** on `reference.patch` `flaky_runs` times in a row, and **fail** on every
   patch in `mutants/` (wrong but plausible solutions: a partial fix, a forgotten edge
   case, a broken project convention). A mutant that passes means the tests are too weak.
   `run` refuses a task without a passing `validation.json`.
2. **A/A noise floor.** Run the arms `plain` and `plain-b` (both plain Claude). Whatever gap
   appears between them is chance. The report calls the plugin better only if its
   confidence interval is above 0 **and** its gap is bigger than the A/A interval.
3. **No way to see the answers.** Hidden tests live only in `evals/tasks/<id>/hidden/`.
   The agent works in a fresh clone of the target repo, and loads a copy of the plugin
   without `evals/`, `tests/` and `.git`, so `${CLAUDE_PLUGIN_ROOT}` can't reach them.
4. **No credit for its own tests.** (If the original tests fail and the agent had edited some of them, they run again with its edits; a pass then counts but is marked ✎ for review. Deleted tests still run.) Grading takes the agent's diff, drops excluded paths
   (`.claude/`, `CLAUDE.md`, `docs/specs/`, and the task's `protected` paths such as
   `tests/`), applies it to a clean checkout, then adds the hidden tests and runs them.
5. **Same simulated user for every arm.** The plugin asks questions (grill-me, one at a
   time), so a headless run needs someone to answer. `prompts/simulated-user.md` answers
   from the task's private `user-brief.md`, only what is asked, never volunteering a hidden
   requirement. Plain Claude gets the same answers if it asks the same questions.
6. **Isolation.** Every session runs with `env -i` (a short allowlist of variables), a fake
   `HOME` and a fresh `CLAUDE_CONFIG_DIR` holding only the login. So this machine's
   project memory, synced skills, plugins and settings reach neither arm.
7. **Live checks, because fakes can lie.** Hidden tests use fakes (a fake `claude`, mock
   transports), so they only prove the code does what the test author imagined. A task can
   add `live_checks`: commands run against the real dependency (e.g. a real `claude -p`)
   after the hidden tests pass. This was found the hard way: the `claude-code-provider`
   reference passed all 9 hidden tests, yet in real use the model said "the tools aren't
   available" in 2 of 5 runs. That version is now the `old-tool-prompt` mutant, and only the
   live check catches it. `validate` records which check caught each mutant.
8. **Regression baseline.** `validate` runs the regression tests on the untouched repo; tests
   that already fail in this sandbox go in `regression_deselect`, so a run isn't failed for
   them.
9. **Leakage (long term).** A task that a memory has already seen is never scored again
   for that memory, or the "improvement" is just remembering the answer.

Not built yet: the blind quality judge (pairwise diffs, both orders, calibrated on
reference-vs-mutant pairs and on your own blind ratings), and the long-term sequence runner.

## A task

```
evals/tasks/<id>/
  task.json        repo + commit, setup commands, test command, protected paths
  prompt.md        what the user types: usually short and missing things
  user-brief.md    what the user really wants, including the hidden requirements
  hidden/          the hidden acceptance tests, copied to hidden_dest at grading
  reference.patch  a correct solution (source only)
  mutants/*.patch  at least 2 wrong-but-plausible solutions
  validation.json  written by validate
```

Question tasks (`"kind": "question"`) have `answer-key.json` with `must` and `must_not`
facts instead of tests; each fact is checked separately against the final answer.

`toy-slugify` is a tiny fixture task for testing this harness, not part of any comparison.

## Commands

```sh
python3 evals/eval.py validate <task>...
python3 evals/eval.py run --tasks a,b --arms plain,plain-b,plugin --reps 3 \
    [--model claude-sonnet-5-5] [--sim-model claude-sonnet-5-5] [--budget 30]
python3 evals/eval.py grade evals/results/<stamp>/<task>/<arm>/rep0
python3 evals/eval.py report evals/results/<stamp>
```

Runs use only a claude.ai subscription login: `run` (and `validate` for tasks with live checks) refuses to start if `ANTHROPIC_API_KEY` or a similar per-token variable is set, or if `claude auth status` is not an OAuth subscription login, and the whole batch stops at the first usage-limit error instead of waiting or retrying. `--budget` (default $30) is a hard cap on the batch: agent, simulated user and plugin setup together. The runner stops before a run that would likely cross it. Arms are in `arms.json`. Jobs run in a shuffled order so drift over time hits all arms
alike. Results go to `evals/results/` (gitignored): per run a `transcript.json`,
`diff.patch`, `grade.json` and `meta.json`; per batch a `report.md` with the paired
success-rate difference and a 95% bootstrap interval over tasks and reps.
