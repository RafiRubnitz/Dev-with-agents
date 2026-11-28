# Tickets guide: GitHub Issues

Adapted from Matt Pocock's `issue-tracker-github.md` (MIT, github.com/mattpocock/skills).

## Detect
`git remote -v` points at `github.com`, and `gh repo view --json hasIssuesEnabled` says `true`.

## Read state
- **List open:** `gh issue list --state open --json number,title,labels,assignees --limit 100`
  (add `--label <l>` to filter).
- **Read one:** `gh issue view <n> --json number,title,state,body,labels,assignees,comments`.
- **Open blockers:** `gh api repos/{owner}/{repo}/issues/<n> --jq .issue_dependencies_summary.blocked_by`
  (0 means it can start). To name them:
  `gh issue view <n> --json blockedBy --jq '[.blockedBy.nodes[] | select(.state == "OPEN") | .number]'`.
  Where dependencies aren't used, look for a `Blocked by: #<n>` line at the top of the body.
- **Why it's in its status:** the last comments and the label history
  (`gh api repos/{owner}/{repo}/issues/<n>/timeline --jq '.[] | select(.event=="labeled" or .event=="closed" or .event=="reopened") | {event, label: .label.name, actor: .actor.login, created_at}'`).

`gh` infers the repo from `git remote -v` inside a clone.

## Statuses
Open or closed, plus labels. No status labels by default. Find the ones in use with
`gh label list --limit 100`, and note in memory which labels mean which status.

## Create
- **Create:** `gh issue create --title "..." --body-file <file>` (or a heredoc body).
- **Sub-issue of a parent:** `gh issue create --parent <parent> ...` or
  `gh issue edit <parent> --add-sub-issue <child>` (`gh` 2.94+). Older `gh`: put `Part of #<parent>`
  at the top of the body.
- **Blocked by:** `gh issue create --blocked-by <n>,<n> ...` or
  `gh issue edit <child> --add-blocked-by <blocker>` (`gh` 2.94+). Older `gh`: a
  `Blocked by: #<n>, #<n>` line at the top of the body.
- **Comment / labels / close:** `gh issue comment <n> --body "..."`,
  `gh issue edit <n> --add-label "..." --remove-label "..."`; to close, comment first, then
  `gh issue close <n>`.

Create blockers first, so later tickets can reference real numbers.

## Set up
Issues are on by default. If they are off: `gh repo edit --enable-issues`. Create the status
labels the user agreed on with `gh label create <name>`.

## Traps
- In a fork, `gh` can default to the upstream repo. Before the first create in a session, check
  `gh repo view --json nameWithOwner` and confirm it is the user's repo.
- `gh issue view --json blockedBy` lists closed blockers too; filter by state.
- `gh issue close --comment` on an already-closed issue drops the comment and still exits 0.
- Issues and PRs share numbers: `#42` may be a PR (`gh pr view 42`).
