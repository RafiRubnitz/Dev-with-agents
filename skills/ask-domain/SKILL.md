---
name: ask-domain
description: "Look up what project-specific words mean here, cheaply, before guessing: checks the glossary and the Domain agent's memory, and sends only the words it can't resolve (or that have several meanings) to the Domain agent in one call. Use whenever a request uses a term, module name, or jargon whose meaning depends on this project, and in step 1 of the grill."
---

# Ask domain

Two tiers. First this skill reads what is already written down. Only what it can't resolve goes to the Domain agent, because every subagent call costs time and tokens.

## What is written down

### Glossary

!`root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"; if [ -f "$root/GLOSSARY-MAP.md" ]; then echo "(multi-context: GLOSSARY-MAP.md)"; cat "$root/GLOSSARY-MAP.md"; elif [ -f "$root/GLOSSARY.md" ]; then cat "$root/GLOSSARY.md"; else echo "NO_GLOSSARY"; fi`

### Domain agent's memory

!`cat "$(git rev-parse --show-toplevel 2>/dev/null || pwd)/.claude/agent-memory/dev-with-agents-domain/MEMORY.md" 2>/dev/null || echo "NO_DOMAIN_MEMORY"`

## Which words to look up

A word goes through this skill when **its meaning in the request depends on the project**. Three kinds:

- A **project concept**, even if the word is ordinary: "the weekly report".
- A **reference to something specific** the user assumes you know: "the button", "that flow".
- A word that **can mean several things here**: "admin", when the project has several kinds of admins.

A word whose meaning is clear without the project ("PDF", "export", "timeout") doesn't.

## Steps

1. List the words from the request that qualify.
2. For each, look in the glossary and the memory above. With a multi-context map, read the glossary of the context the request is about.
   - **Found, one meaning:** resolved. Use the glossary's term from now on (not the words it lists under `_Avoid_`).
   - **Not found, or several meanings:** keep it for step 3.
3. If anything is left, call the `dev-with-agents:domain` agent **once** with all the leftover words and the user's sentence around them: "Explain these words as used in this project: ...". Related words explain each other.
4. Whatever Domain marks **unknown** or **ambiguous** goes to the user, **one question at a time**, each with your best guess as the recommended answer. Never guess silently.
5. When the user explains a word:
   - If it says what the term **means**, a definition a person on the team should know too, it is a glossary candidate. Take Domain's draft entry (or write one in the same format), show it to the user, and on approval pass it to the `dev-with-agents:docs` agent to write. Domain and this skill never write the glossary.
   - If it's about **how to find** something, only useful to an agent, call `dev-with-agents:domain` to remember it in its memory.

Done when every word is resolved, by the glossary, by Domain, or by the user.

If both sections above say `NO_...` and no Domain agent is set up, tell the user once that `/dev-with-agents:setup` hasn't run, and ask about the words directly.
