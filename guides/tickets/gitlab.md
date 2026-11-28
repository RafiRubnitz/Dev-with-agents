# Tickets guide: GitLab Issues

Adapted from Matt Pocock's `issue-tracker-gitlab.md` (MIT, github.com/mattpocock/skills).

## Detect
`git remote -v` points at `gitlab.com` or a self-hosted GitLab, and `glab repo view` works.

## Read state
- **List open:** `glab issue list -O json` (add `--label <l>`).
- **Read one:** `glab issue view <n> --comments` (`-F json` for machine-readable).
- **Blockers:** `glab api projects/:id/issues/<n>/links` and keep `link_type == "is_blocked_by"`
  links to open issues; on the free tier look for a `Blocked by: #<n>` line in the description.

## Statuses
Open or closed, plus labels (scoped labels like `status::doing` are common). `glab label list`
shows the ones in use.

## Create
- **Create:** `glab issue create --title "..." --description "..."`.
- **Link to parent:** `glab issue create --linked-issues <parent> --link-type relates_to`, and
  `Part of #<parent>` at the top of the description.
- **Blocked by:** post `/blocked_by #<n>` as a note (`glab issue note <child> --message "/blocked_by #<n>"`)
  on Premium/Ultimate; otherwise a `Blocked by: #<n>` line.
- **Comment / labels / close:** `glab issue note <n> --message "..."`,
  `glab issue update <n> --label "..." --unlabel "..."`; close with `glab issue close <n>` after a note
  (it takes no comment).

## Set up
Issues are on by default for a GitLab project. Create agreed labels with `glab label create`.

## Traps
- GitLab calls comments "notes" and PRs "merge requests" (`glab mr ...`).
- Issues and MRs have separate numbers.
- Native blocking links are a paid feature.
