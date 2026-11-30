# Docs guide: files in the repo

Markdown files committed with the code. The default.

## Detect
Any of: `README.md`, `docs/`, `GLOSSARY.md`, `GLOSSARY-MAP.md`, `docs/adr/`, `CLAUDE.md`,
`CONTRIBUTING.md`, `*.md` next to code.

## Layout
Learn it from the tree: `find . -name '*.md' -not -path './node_modules/*' -not -path './.git/*'`.
Note in memory which folder holds what (user docs, architecture, specs, runbooks), and how
files in it are named and shaped, so new docs match.

Specs from the grill live in `docs/specs/<feature>/requirements.md` (and `spec.md` when
`to-spec` publishes locally).

## Glossary and decisions
- **Glossary:** `GLOSSARY.md` at the root; with several contexts, `GLOSSARY-MAP.md` at the root
  points to one `GLOSSARY.md` per context. Format: [GLOSSARY-FORMAT.md](GLOSSARY-FORMAT.md).
- **Decisions:** `docs/adr/NNNN-slug.md`, numbered in order. Format and when one is worth
  writing: [ADR-FORMAT.md](ADR-FORMAT.md).

Create these lazily, when the first term or decision arrives.

## Write
1. Edit the file directly. Keep the existing style of the folder.
2. Glossary entry: add it under the right subheading, alphabetical if the file is.
3. Decision: next free number, the short template, link it from related docs if they list ADRs.
4. Don't commit; the caller decides.

## Set up
If there are no docs at all, propose: `README.md` (what and how to run), `GLOSSARY.md`
(created with the first term), `docs/adr/` (with the first decision), `docs/specs/`
(with the first grill). Create only what the user agrees to.

## Traps
- Two glossaries (`CONTEXT.md` from old Matt skills and `GLOSSARY.md`): ask which is current
  before writing.
- Generated docs (API references, changelogs from tools) are overwritten by their generator;
  fix the source instead.
