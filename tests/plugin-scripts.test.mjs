// Tests for record-lesson.sh, check-guides.sh and setup's check-env.sh.
// Run from the repo root: node --test tests/*.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const LESSON = path.join(root, "scripts/record-lesson.sh");
const GUIDES = path.join(root, "scripts/check-guides.sh");
const ENV = path.join(root, "skills/setup/check-env.sh");

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), "dwa-test-"));
const repo = () => {
  const d = tmp();
  spawnSync("git", ["init", "-q", d]);
  return d;
};
const run = (cmd, args, opts) => spawnSync(cmd, args, { encoding: "utf8", ...opts });

// ---------- record-lesson.sh ----------

const lesson = (cwd, o = {}) => {
  const v = {
    agent: "qa", title: "npm test needs docker", source: "README.md:42", says: "npm test runs offline",
    actual: "npm test fails without docker", "evidence-cmd": "npm test", "evidence-out": "ECONNREFUSED", ...o,
  };
  const flags = Object.entries(v).filter(([, x]) => x !== undefined).flatMap(([k, x]) => [`--${k}`, x]);
  return run("bash", [LESSON, ...flags], { cwd });
};
const lessons = (d) => {
  const dir = path.join(d, ".claude/lessons");
  return fs.existsSync(dir) ? fs.readdirSync(dir).sort().map((f) => path.join(dir, f)) : [];
};

test("lesson: writes an open lesson with every section", () => {
  const d = repo();
  const r = lesson(d);
  assert.equal(r.status, 0, r.stderr);
  const [f] = lessons(d);
  assert.match(path.basename(f), /^\d{4}-\d{2}-\d{2}-npm-test-needs-docker\.md$/);
  const t = fs.readFileSync(f, "utf8");
  for (const s of ["title: npm test needs docker", "found_by: qa", "source: README.md:42", "status: open",
    "## What the source says", "## What actually happens", "## Evidence", "$ npm test", "ECONNREFUSED"])
    assert.ok(t.includes(s), s);
});

test("lesson: refuses missing or blank evidence", () => {
  const d = repo();
  for (const k of ["agent", "title", "source", "says", "actual", "evidence-cmd", "evidence-out"]) {
    assert.equal(lesson(d, { [k]: undefined }).status, 2, `without ${k}`);
    assert.equal(lesson(d, { [k]: "  " }).status, 2, `blank ${k}`);
  }
  assert.deepEqual(lessons(d), []);
});

test("lesson: a flag without a value is a clear error", () => {
  const r = run("bash", [LESSON, "--agent", "qa", "--title"], { cwd: repo() });
  assert.equal(r.status, 2);
  assert.match(r.stderr, /--title needs a value/);
});

test("lesson: one open lesson per source; --force adds another; a closed one doesn't block", () => {
  const d = repo();
  assert.equal(lesson(d).status, 0);
  const dup = lesson(d, { title: "other words" });
  assert.equal(dup.status, 3);
  assert.match(dup.stderr, /already covers README.md:42/);
  assert.equal(run("bash", [LESSON, "--force", ...["--agent", "qa", "--title", "t2", "--source", "README.md:42", "--says", "s", "--actual", "a", "--evidence-cmd", "c", "--evidence-out", "o"]], { cwd: d }).status, 0);
  assert.equal(lessons(d).length, 2);
  for (const f of lessons(d)) run("bash", [LESSON, "close", f, "--resolution", "fixed"], { cwd: d });
  assert.equal(lesson(d, { title: "third" }).status, 0);
});

test("lesson: a source that only starts the same is a different source", () => {
  const d = repo();
  assert.equal(lesson(d, { source: "README.md:4" }).status, 0);
  assert.equal(lesson(d, { source: "README.md:42" }).status, 0);
});

test("lesson: shell-looking text is written literally", () => {
  const d = repo();
  assert.equal(lesson(d, { says: "$(whoami) `id` $HOME", "evidence-out": "line1\nline2 $PATH" }).status, 0);
  const t = fs.readFileSync(lessons(d)[0], "utf8");
  assert.ok(t.includes("$(whoami) `id` $HOME"));
  assert.ok(t.includes("line1\nline2 $PATH"));
});

test("lesson: Hebrew titles get distinct names; a multi-line source is kept on one line and still deduped", () => {
  const d = repo();
  assert.equal(lesson(d, { title: "הטסטים צריכים דוקר", source: "a" }).status, 0);
  assert.equal(lesson(d, { title: "פער אחר", source: "b" }).status, 0);
  const names = lessons(d).map((f) => path.basename(f));
  assert.notEqual(names[0], names[1]);
  for (const n of names) assert.match(n, /-gap-\d+\.md$/);
  assert.equal(lesson(d, { source: "docs/x.md\nline 3" }).status, 0);
  assert.equal(lesson(d, { source: "docs/x.md\nline 3", title: "again" }).status, 3);
});

test("lesson close: closes, appends the resolution, refuses twice, refuses without resolution", () => {
  const d = repo();
  lesson(d);
  const [f] = lessons(d);
  assert.equal(run("bash", [LESSON, "close", f], { cwd: d }).status, 2);
  assert.equal(run("bash", [LESSON, "close", f, "--resolution", "  "], { cwd: d }).status, 2);
  assert.equal(run("bash", [LESSON, "close", f, "--resolution"], { cwd: d }).status, 2);
  const r = run("bash", [LESSON, "close", f, "--resolution", "README fixed", "--by", "docs"], { cwd: d });
  assert.equal(r.status, 0, r.stderr);
  const t = fs.readFileSync(f, "utf8");
  assert.match(t, /^status: closed$/m);
  assert.match(t, /## Resolution\n.+Z: README fixed \(by docs\)/);
  assert.equal(run("bash", [LESSON, "close", f, "--resolution", "x"], { cwd: d }).status, 2);
  assert.equal(run("bash", [LESSON, "close", path.join(d, "nope.md"), "--resolution", "x"], { cwd: d }).status, 2);
  assert.equal(run("bash", [LESSON, "close"], { cwd: d }).status, 2);
});

// ---------- check-guides.sh ----------

test("guides: the plugin's own guides all pass", () => {
  const r = run("bash", [GUIDES], { cwd: tmp() });
  assert.equal(r.status, 0, r.stdout);
  assert.doesNotMatch(r.stdout, /FAIL/);
  assert.match(r.stdout, /OK .*tickets\/github\.md/);
});

test("guides: a project guide missing a section fails and names it; TEMPLATE and -FORMAT files are skipped", () => {
  const d = tmp();
  const g = path.join(d, "guides/tickets");
  fs.mkdirSync(g, { recursive: true });
  const template = fs.readFileSync(path.join(root, "guides/tickets/TEMPLATE.md"), "utf8");
  const sections = template.split("\n").filter((l) => l.startsWith("## "));
  fs.writeFileSync(path.join(g, "full.md"), sections.join("\n\ntext\n\n"));
  fs.writeFileSync(path.join(g, "short.md"), sections.slice(1).join("\n"));
  fs.writeFileSync(path.join(g, "NOTES-FORMAT.md"), "nothing");
  fs.writeFileSync(path.join(g, "TEMPLATE.md"), "nothing");
  const r = run("bash", [GUIDES, path.join(d, "guides")]);
  assert.equal(r.status, 1);
  assert.match(r.stdout, /OK .*full\.md/);
  assert.match(r.stdout, new RegExp(`FAIL .*short\\.md: missing ${sections[0].slice(3)}`));
  assert.doesNotMatch(r.stdout, /FORMAT|TEMPLATE/);
});

test("guides: an unknown agent folder is skipped, an empty folder is not an error", () => {
  const d = tmp();
  fs.mkdirSync(path.join(d, "guides/nobody"), { recursive: true });
  fs.mkdirSync(path.join(d, "guides/docs"), { recursive: true });
  const r = run("bash", [GUIDES, path.join(d, "guides")]);
  assert.equal(r.status, 0, r.stdout);
  assert.match(r.stdout, /SKIP .*nobody/);
  assert.doesNotMatch(r.stdout, /FAIL/);
});

test("guides: with no argument, also checks the project's .claude/guides", () => {
  const d = tmp();
  fs.mkdirSync(path.join(d, ".claude/guides/domain"), { recursive: true });
  fs.writeFileSync(path.join(d, ".claude/guides/domain/wiki.md"), "## Nothing\n");
  const r = run("bash", [GUIDES], { cwd: d });
  assert.equal(r.status, 1);
  assert.match(r.stdout, /FAIL .*\.claude\/guides\/domain\/wiki\.md/);
});

// ---------- check-env.sh ----------

const env = (dir, extra = {}, home) => {
  const h = home ?? tmp();
  const e = { PATH: process.env.PATH, HOME: h, ...extra };
  return run("bash", [ENV, dir], { env: e });
};
const line = (out, key) => out.split("\n").find((l) => l.includes(key)) ?? "";
const settings = (dir, file, obj) => {
  fs.mkdirSync(path.dirname(path.join(dir, file)), { recursive: true });
  fs.writeFileSync(path.join(dir, file), JSON.stringify(obj, null, 2));
};

test("env: a clean repo passes, with a warning about transcript retention", () => {
  const r = env(repo());
  assert.equal(r.status, 0, r.stdout);
  assert.match(line(r.stdout, "auto-memory"), /^OK/);
  assert.match(line(r.stdout, "subagent-depth"), /^OK/);
  assert.match(line(r.stdout, "transcripts"), /^WARN/);
  assert.equal((r.stdout.match(/^OK +git-tracked/gm) || []).length, 7);
});

test("env: not a directory, or not a git repo, fails", () => {
  assert.equal(env("/nonexistent/dir").status, 1);
  const r = env(tmp());
  assert.equal(r.status, 1);
  assert.match(r.stdout, /FAIL git: .* not a git repository/);
});

test("env: auto memory off by env var fails; =0 doesn't", () => {
  assert.equal(env(repo(), { CLAUDE_CODE_DISABLE_AUTO_MEMORY: "1" }).status, 1);
  assert.equal(env(repo(), { CLAUDE_CODE_DISABLE_AUTO_MEMORY: "0" }).status, 0);
});

test("env: autoMemoryEnabled follows settings precedence (user < project < local)", () => {
  const d = repo();
  const h = tmp();
  settings(h, ".claude/settings.json", { autoMemoryEnabled: false });
  assert.equal(env(d, {}, h).status, 1, "user false");
  settings(d, ".claude/settings.json", { autoMemoryEnabled: true });
  assert.equal(env(d, {}, h).status, 0, "project true overrides user false");
  settings(d, ".claude/settings.local.json", { autoMemoryEnabled: false });
  const r = env(d, {}, h);
  assert.equal(r.status, 1, "local false overrides project true");
  assert.match(line(r.stdout, "auto-memory"), /settings\.local\.json/);
});

test("env: subagent depth below 2 or not a number warns", () => {
  for (const [v, want] of [["1", /^WARN/], ["0", /^WARN/], ["abc", /^WARN/], ["2", /^OK/], ["5", /^OK/]])
    assert.match(line(env(repo(), { CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH: v }).stdout, "subagent-depth"), want, v);
});

test("env: cleanupPeriodDays below 30 warns, 30 or more is OK, and the later file wins", () => {
  const d = repo();
  const h = tmp();
  settings(h, ".claude/settings.json", { cleanupPeriodDays: 365 });
  assert.match(line(env(d, {}, h).stdout, "transcripts"), /^OK .*365/);
  settings(d, ".claude/settings.json", { cleanupPeriodDays: 7 });
  assert.match(line(env(d, {}, h).stdout, "transcripts"), /^WARN .*7/);
});

test("env: an ignored agent-memory, lessons or learnings path fails and names the rule", () => {
  const d = repo();
  fs.writeFileSync(path.join(d, ".gitignore"), ".claude/\n");
  const r = env(d);
  assert.equal(r.status, 1);
  assert.equal((r.stdout.match(/^FAIL git-ignored/gm) || []).length, 7);
  assert.match(r.stdout, /\.gitignore:1:\.claude\//);
});
