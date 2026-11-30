# Tickets guide: local markdown

Adapted from Matt Pocock's `issue-tracker-local.md` (MIT, github.com/mattpocock/skills).

## Detect
A `tickets/` folder (or `.scratch/` from Matt's skills) with one markdown file per ticket.
Memory records the exact folder.

## Read state
- One feature per directory: `tickets/<feature-slug>/`, with `spec.md` and
  `issues/<NN>-<slug>.md`, numbered from `01`.
- **List open:** `ls tickets/*/issues/*.md 2>/dev/null | xargs -r grep -iL '^Status: done'` (no output means no open tickets).
- **Read one:** read the file; its history is under `## Comments` at the bottom.
- **Blockers:** the `Blocked by: NN, NN` line near the top. A ticket can start when every file
  it lists has `Status: done`.

## Statuses
A `Status:` line near the top of each file. Defaults: `ready`, `doing`, `blocked`, `done`.

## Create
Write a new file `tickets/<feature-slug>/issues/<NN>-<slug>.md`, one ticket per file, blockers
first:

```markdown
# <NN>: <title>

Status: ready
Blocked by: <NN, NN or "none">

<what to build, acceptance criteria>

## Comments
```

## Set up
`mkdir -p tickets` and commit it. Make sure it isn't git-ignored.

## Traps
- A combined tickets file breaks the one-file-per-ticket convention; split it.
- Status lines edited by hand drift in spelling (`Done` vs `done`); match case-insensitively.
