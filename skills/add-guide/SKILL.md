---
name: add-guide
description: "Add a guide for a system an agent works with (a ticket tracker, a docs space, a knowledge source), or fix a guide that doesn't fit this project: from the system's docs and what you tell it, it writes a guide in the agent's template, keeps project-specific facts for the agent's memory, and can send the guide to the plugin as a PR. Usage: /dev-with-agents:add-guide <system> [docs link]."
disable-model-invocation: true
---

# Add a guide

A **guide** says how a system works in general: the same in every project that uses it, so it can live in the plugin. The agent's **memory** says how *this* project uses that system. This skill writes the first and hands the second to the agent, so a guide never carries one project's details.

The guide is saved in this project, at `.claude/guides/<agent>/<system>.md`, where it works right away and wins over a plugin guide of the same name. Sending it to the plugin as a PR is optional, at the end.

Two rules for the whole skill:

- **One question at a time**, always with a recommended answer the user can accept in a word. If there are many, ask the most important first; the user can say "the rest by your recommendation".
- **Find the facts yourself; ask only what you can't find.** Read the system's docs and try its commands before asking.

## The guides that exist

Templates and plugin guides:

!`d="${CLAUDE_PLUGIN_ROOT:-}"; [ -n "$d" ] || d="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/dev-with-agents/*/ 2>/dev/null | sort -V | tail -1)"; cd "$d/guides" 2>/dev/null && for a in */; do echo "${a%/}: $(ls "$a" | grep -v -e '^TEMPLATE.md$' -e -FORMAT.md | sed 's/\.md$//' | tr '\n' ' ')"; done || echo "PLUGIN_GUIDES_NOT_FOUND"`

This project's guides:

!`root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"; ls -R "$root/.claude/guides" 2>/dev/null || echo "none"`

The plugin's guides are at `${CLAUDE_PLUGIN_ROOT}/guides/`. If that variable is empty, use the newest of `ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/dev-with-agents/*/guides`.

## 1. Which agent, which system

- **System:** the first argument (`jira`, `notion`, `linear`). Use a short lowercase name; it becomes the file name.
- **Agent:** the one whose work the system serves: a ticket tracker → `tickets`, a place docs live → `docs`, a source of knowledge about the project (code search, a spec index) → `domain`. Only agents with a `TEMPLATE.md` above can have guides. If it isn't clear, ask, with your recommendation.
- **New or a fix?** If a guide of that name already exists (in the plugin or in this project), this is a **fix**: start from that guide, and ask only about what doesn't fit. Otherwise start from the agent's `TEMPLATE.md`.

## 2. Gather the facts

1. **Read the system's docs.** If the user gave a link, fetch it (and the pages it links to that answer the template's sections). If not, ask once for one (recommended: the system's CLI or API reference); if there is none, work from what you can try and what the user tells you.
2. **Try it here**, if the system is reachable from this project: run the read commands for real (list, read one item), and keep only what worked. Never run a command that changes anything in the system.
3. **Fill what's left by asking**, one question at a time, section by section of the template, each question with your best guess as the recommended answer.

## 3. Sort every fact: guide or project

For each fact, one test: **would this still be true in another project that uses the same system?**

- **Yes → the guide.** "`jira issue list --plain` lists issues", "Jira has no built-in 'blocked' status; blockers are issue links", "the CLI paginates at 50".
- **No → the project.** "label `p0` means drop everything", "mobile tickets are in project `MOB`", "our space is `ENG`", a URL or path of this project.

If a fact could go either way, ask the user, with your recommendation. A guide may show how a project-specific value is used through a placeholder (`jira issue list -p <PROJECT>`), never the value itself.

## 4. Show both, then write

Show the user, before writing anything:

1. The guide draft, section by section in the template's order.
2. The project lines, as they would go into the agent's `## Learned`.

Let them change either. Then:

1. **Write the guide** to `.claude/guides/<agent>/<system>.md` (create the folders). Every section of the template must be there, under the same `## ` headings.
2. **Check it:**

   ```bash
   bash "${CLAUDE_PLUGIN_ROOT}/scripts/check-guides.sh" .claude/guides
   ```

   On `FAIL`, add the missing section and check again.
3. **Hand the project lines to the agent.** Call `dev-with-agents:<agent>` once: "Remember these lines in your `## Learned`, in `.claude/agent-memory/dev-with-agents-<agent>/MEMORY.md` (from add-guide, for the `<system>` guide): ...". Never write an agent's memory yourself. If there are no project lines, skip this.

## 5. Let the agent load it

An agent loads only the guides its memory's `Guides:` line names, and that line is in `## Setup`, which only the setup writes. So tell the user: re-run `/dev-with-agents:setup` now, and it will pick up the new guide and confirm the agent uses it. Recommend it; don't run it yourself.

## 6. Offer a PR to the plugin

Ask once: "Send this guide to the dev-with-agents plugin as a pull request, so other projects get it?" Recommended: **no**, since it already works here. Say yes only if the user does; a PR is public.

If yes:

1. **Leak check.** Run the leak check with the project's own names, plus the labels, project keys and names from the project lines in step 3:

   ```bash
   bash "${CLAUDE_PLUGIN_ROOT}/scripts/check-guide-leaks.sh" .claude/guides/<agent>/<system>.md --term "<label>" --term "<key>"
   ```

   Show the user each `LEAK` line and fix the guide where they agree (move the fact to the project lines, or replace it with a placeholder). Run it again until it prints `OK` or the user accepts what's left.
2. **If `gh` is logged in** (`gh auth status`), in a temporary directory outside this project:

   ```bash
   tmp="$(mktemp -d)" && cd "$tmp"
   gh repo fork RafiRubnitz/dev-with-agents --clone --default-branch-only
   cd dev-with-agents && git switch -c guide/<agent>-<system>
   cp <project>/.claude/guides/<agent>/<system>.md guides/<agent>/<system>.md
   bash scripts/check-guides.sh guides
   git add guides/<agent>/<system>.md && git commit -m "Add <system> guide for the <agent> agent"   # or "Fix ..." for a fix
   git push -u origin guide/<agent>-<system>
   gh pr create --repo RafiRubnitz/dev-with-agents --head "$(gh api user -q .login):guide/<agent>-<system>" --title "<agent> guide: <system>" --body "<body>"
   ```

   The body says which agent the guide is for, whether it's new or a fix (for a fix, what was wrong in the plugin's guide), where the facts came from (the docs link, the commands that were tried and worked), and that `check-guides.sh` passed. Give the user the PR link.
3. **If `gh` is not logged in,** don't log in for them. Tell them the steps above and where the ready file is, so they can open the PR themselves.

## Done

Tell the user in a few lines: the guide's path, what went to the agent's memory, whether to re-run setup, and the PR link if there is one. Suggest committing `.claude/guides/` with the rest of `.claude/`.
