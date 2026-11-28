---
name: to-spec
description: "Turn the grill's requirements file and the conversation into a spec and publish it where this project keeps tickets: no interview, just synthesis of what was already discussed."
disable-model-invocation: true
---

<!-- Adapted from Matt Pocock's to-spec (MIT, github.com/mattpocock/skills): reads our requirements file and asks our agents instead of Matt's setup config. -->

# To spec

Take the requirements file, the conversation and your understanding of the code, and produce a spec. Do **not** interview the user; synthesize what you already know. The one check with the user (step 3) is one question.

## 1. Gather

- Read `docs/specs/<feature>/requirements.md` (the user names the feature, or it's the one from the grill in this conversation). Its Goal, Expectations, Must-not and Decisions are the backbone of the spec. Every `[test, required]` point must show up in Testing Decisions.
- Explore the code if you haven't. Use the glossary's vocabulary throughout; if a project word is unclear, run the `ask-domain` skill. Respect ADRs in the area you touch; if the spec contradicts one, say so explicitly.

## 2. Find the seams

Sketch where the feature will be tested. Prefer existing seams, as high as possible; the fewer seams, the better (ideally one). For prior art, ask `dev-with-agents:qa` once: "Which tests already exist around <modules>, and which similar tests elsewhere are worth copying?"

## 3. Check the seams with the user

One question, with your recommendation: "I'd test this at <seam(s)>, because <one line>. OK?" Wait for the answer.

## 4. Learn where to publish

Ask `dev-with-agents:tickets`: "How and where do I publish a spec in this project, and which labels or status should it get?" Follow its answer exactly. If the tracker is local files, the spec goes to `docs/specs/<feature>/spec.md`, next to the requirements.

## 5. Write and publish

Use this template, then publish where step 4 said. Tell the user where it is.

<spec-template>

## Problem Statement

The problem the user faces, from the user's perspective (from the requirements' Goal).

## Solution

The solution, from the user's perspective.

## User Stories

A long, numbered list covering every aspect of the feature:

1. As an <actor>, I want a <feature>, so that <benefit>

## Implementation Decisions

The decisions made: modules built or changed, their interfaces, technical clarifications, architectural decisions, schema changes, API contracts, specific interactions.

No file paths or code snippets; they go stale. Exception: a snippet from a prototype that encodes a decision more precisely than prose (a state machine, a schema, a type shape), trimmed to the decision-rich part and marked as from a prototype.

## Testing Decisions

- What makes a good test here: external behaviour only, not implementation details.
- The seams agreed in step 3.
- Every `[test, required]` point from the requirements, as a required test.
- Prior art from QA.
- The `[manual]` points, listed as manual checks for the end.

## Must Not Happen

The requirements' "Must not happen" points, each with how it will be checked.

## Out of Scope

What this spec doesn't cover.

## Further Notes

Anything else, including a link to `docs/specs/<feature>/requirements.md`.

</spec-template>

## Next

Suggest `/dev-with-agents:to-tickets` to break the spec into tickets.
