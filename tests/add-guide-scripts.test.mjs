// Tests for check-guide-leaks.sh, used by the add-guide skill before a PR.
// Run from the repo root: node --test tests/*.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const LEAKS = path.join(root, "scripts/check-guide-leaks.sh");
const run = (args, opts) => spawnSync("bash", [LEAKS, ...args], { encoding: "utf8", ...opts });

const project = (name = "acme-billing", remote = "git@github.com:acmecorp/acme-billing.git") => {
  const d = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "dwa-leak-")), name);
  fs.mkdirSync(d);
  spawnSync("git", ["init", "-q", d]);
  if (remote) spawnSync("git", ["-C", d, "remote", "add", "origin", remote]);
  return d;
};
const guide = (d, text) => {
  const f = path.join(d, ".claude/guides/tickets/jira.md");
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, text);
  return f;
};

test("leaks: a clean general guide passes", () => {
  const d = project();
  const r = run([guide(d, "## Read state\n`jira issue list -p <PROJECT> --plain`\n"), "--project", d]);
  assert.equal(r.status, 0, r.stdout + r.stderr);
  assert.match(r.stdout, /^OK/);
});

test("leaks: the project folder name and the remote owner are found, with line numbers", () => {
  const d = project();
  const r = run([guide(d, "## Detect\nfine\nThe acme-billing board\nask acmecorp admins\n"), "--project", d]);
  assert.equal(r.status, 1);
  assert.match(r.stdout, /LEAK 3: "acme-billing"/);
  assert.match(r.stdout, /LEAK 4: "acmecorp"/);
});

test("leaks: https remotes and gitlab remotes are parsed too", () => {
  const d = project("svc", "https://gitlab.com/bigteam/payments-svc.git");
  const r = run([guide(d, "bigteam\npayments-svc\n"), "--project", d]);
  assert.match(r.stdout, /"bigteam"/);
  assert.match(r.stdout, /"payments-svc"/);
});

test("leaks: --term words, local paths and emails are found; case does not matter", () => {
  const d = project("x", null);
  const f = guide(d, "label P0 means urgent\nsee /home/dana/notes\nC:\\Users\\dana\\x\nmail dana@example.com\n");
  const r = run([f, "--project", d, "--term", "p0"]);
  assert.equal(r.status, 1);
  assert.match(r.stdout, /LEAK 1: "p0"/);
  assert.match(r.stdout, /LEAK 2: a local absolute path/);
  assert.match(r.stdout, /LEAK 3: a local absolute path/);
  assert.match(r.stdout, /LEAK 4: an email address/);
});

test("leaks: a name only matches whole words, and names under 3 characters are ignored", () => {
  const d = project("ab", "git@github.com:me/ab.git");
  const r = run([guide(d, "a table, me and ab\n"), "--project", d]);
  assert.equal(r.status, 0, r.stdout);
  const d2 = project("core");
  const r2 = run([guide(d2, "the corelib module\n"), "--project", d2]);
  assert.equal(r2.status, 0, r2.stdout);
});

test("leaks: bad usage exits 2", () => {
  assert.equal(run([]).status, 2);
  assert.equal(run(["/no/such/file.md"]).status, 2);
  assert.equal(run(["a.md", "--term"]).status, 2);
  assert.equal(run(["a.md", "--bogus", "x"]).status, 2);
});

test("leaks: --help prints usage", () => {
  const r = run(["--help"]);
  assert.equal(r.status, 0);
  assert.match(r.stdout, /Usage: check-guide-leaks\.sh/);
});
