# Domain source guide: files

The default source: the repo itself, read directly. Every project has it.

## Detect
Always present.

## Best for
Everything, when nothing better is set up: terms (`GLOSSARY.md`, `GLOSSARY-MAP.md`),
decisions (`docs/adr/`), requirements (`docs/specs/<feature>/requirements.md`), and the code.

## Query
1. Terms: read `GLOSSARY.md` at the root, or `GLOSSARY-MAP.md` and the glossary of the
   context the question is about. The Docs agent's memory says if the glossary lives elsewhere.
2. Decisions: `ls docs/adr/` and read the ones whose titles touch the question.
3. Code: `Grep` for the word (case-insensitive, also its likely identifiers: camelCase,
   snake_case, plural), then read the definitions, not every use. `git log -S '<word>' --oneline`
   finds when and why something appeared.
4. Answer with `file:line` references.

## Set up
Nothing to set up.

## Traps
- A word that appears in the code is not always the project meaning (a variable called
  `report` is not "the weekly report"). Look for where the concept is defined or named in UI text.
- READMEs go stale. When a README and the code disagree, trust the code and record a gap.
