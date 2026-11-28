---
name: to-tickets
description: "Break a spec, a requirements file, or the current conversation into tracer-bullet tickets, each declaring what blocks it, and publish them where and how the Tickets agent says this project keeps tickets."
disable-model-invocation: true
---

<!-- Adapted from Matt Pocock's to-tickets (MIT, github.com/mattpocock/skills): asks our Tickets agent where and how to publish, carries required tests into tickets, and asks one question at a time. -->

# To tickets

Break a plan, spec or conversation into **tickets**: tracer-bullet vertical slices, each declaring the tickets that **block** it.

## 1. Gather context

Work from what's in the conversation. If the user passes a reference (a spec path, an issue number or URL), read its full body and comments; for a ticket reference, ask `dev-with-agents:tickets` how to read it here. Also read `docs/specs/<feature>/requirements.md` if it exists.

## 2. Explore the code (optional)

If you haven't explored the code yet, do it. Use the glossary's vocabulary in titles and descriptions (`ask-domain` for unclear words) and respect ADRs in the area you touch.

Look for prefactoring that makes the work easier: "make the change easy, then make the easy change".

## 3. Draft vertical slices

<vertical-slice-rules>

- Each slice cuts a narrow but COMPLETE path through every layer (schema, API, UI, tests): vertical, not a horizontal slice of one layer.
- A completed slice is demoable or verifiable on its own.
- Each slice fits in a single fresh context window.
- Any prefactoring goes first.

</vertical-slice-rules>

Give each ticket its **blocking edges**: the tickets that must be done before it can start. No blockers means it can start now.

**Required tests go into tickets.** Every `[test, required]` point in the requirements becomes an acceptance criterion of the ticket that delivers that behaviour, written as "a test checks that ...". Every `[manual]` point goes to the last ticket as a manual check. No point is left out.

**Wide refactors are the exception to vertical slicing.** One mechanical change whose blast radius fans across the codebase (rename a column, retype a shared symbol) can't land green as a vertical slice. Sequence it as **expand–contract**: first add the new form beside the old; then migrate call sites in batches sized by blast radius, each its own ticket blocked by the expand; finally delete the old form in a ticket blocked by every batch. If even the batches can't stay green alone, let them share an integration branch that all block a final integrate-and-verify ticket.

## 4. Check the breakdown with the user

Show the proposed breakdown as a numbered list. For each ticket: **Title**, **Blocked by**, **What it delivers**.

Then ask **one question at a time**, each with your recommendation, and wait for the answer before the next:

1. "Does the granularity feel right? (recommended: yes)"
2. "Are the blocking edges right? (recommended: yes)"
3. "Should any ticket be merged or split? (recommended: no)"

Skip a question the user already answered. Iterate until the user approves.

## 5. Learn how to publish here

Ask `dev-with-agents:tickets`: "How do I create tickets here: commands or file layout, how to link a parent, how to set blockers, which labels or status to apply, and the traps?" Follow its answer exactly. You create the tickets yourself; the Tickets agent only reads.

If it says there is no ticket system, tell the user to run `/dev-with-agents:setup`, and stop.

## 6. Publish

Publish in dependency order (blockers first), so each ticket can reference its blockers' real identifiers. Use the tracker's native blocking link where it has one. If the source was an existing ticket, make each new ticket its sub-ticket. Don't close or change a parent ticket.

Each ticket:

<ticket-template>

## Parent

The parent's title and reference, if any.

## What to build

The end-to-end behaviour this ticket makes work, from the user's perspective, not layer by layer.

## Acceptance criteria

- [ ] Criterion 1
- [ ] A test checks that <required test point>

## Blocked by

A reference to each blocking ticket, or "None (can start now)". Omit when set as native links.

</ticket-template>

No file paths or code snippets (they go stale), except a prototype snippet that encodes a decision, trimmed and marked.

Tell the user what you published, with links or paths. Suggest `/dev-with-agents:implement <first ticket>`.
