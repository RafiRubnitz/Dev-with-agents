// Tests for the two scripts behind self-reflection: session-chunks.mjs and record-learning.sh.
// Run from the repo root: node --test tests/*.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const CHUNKS = path.join(root, "scripts/session-chunks.mjs");
const RECORD = path.join(root, "scripts/record-learning.sh");

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), "sr-test-"));
const jsonl = (dir, name, rows) => {
  const f = path.join(dir, `${name}.jsonl`);
  fs.writeFileSync(f, rows.map((r) => (typeof r === "string" ? r : JSON.stringify(r))).join("\n") + "\n");
  return f;
};
const chunk = (...args) => spawnSync("node", [CHUNKS, ...args], { encoding: "utf8" });
const user = (content, extra = {}) => ({ type: "user", message: { content }, ...extra });
const asst = (content) => ({ type: "assistant", message: { content } });
const boundary = { type: "system", subtype: "compact_boundary" };

// ---------- session-chunks.mjs ----------

test("chunks: usage error without arguments", () => {
  const r = chunk();
  assert.equal(r.status, 2);
  assert.match(r.stderr, /usage/);
});

test("chunks: a missing file is a clear error, not a stack trace", () => {
  const d = tmp();
  const r = chunk(path.join(d, "nope.jsonl"), path.join(d, "out"));
  assert.equal(r.status, 1);
  assert.match(r.stderr, /no such file/);
  assert.doesNotMatch(r.stderr, /at Object/);
});

test("chunks: bad --max-chars is refused", () => {
  const d = tmp();
  const f = jsonl(d, "s", [user("hi")]);
  for (const v of ["abc", "0", "10"]) assert.equal(chunk(f, path.join(d, "o"), "--max-chars", v).status, 2);
});

test("chunks: empty file, garbage and meta-only lines give no chunks", () => {
  const d = tmp();
  for (const rows of [[], ["not json", "{", user("x", { isMeta: true }), { type: "summary" }]]) {
    const r = chunk(jsonl(d, "s", rows), path.join(d, "o"));
    assert.equal(r.status, 0);
    assert.deepEqual(JSON.parse(r.stdout).chunks, []);
  }
});

test("chunks: keeps L numbers, roles, Hebrew; renders tools; skips thinking, images, compact summaries", () => {
  const d = tmp();
  const f = jsonl(d, "s", [
    user("תמיד לענות בעברית"),
    asst([
      { type: "thinking", thinking: "SECRET-THOUGHT" },
      { type: "text", text: "בסדר" },
      { type: "tool_use", name: "Bash", input: { command: "x".repeat(1000) } },
    ]),
    user([{ type: "tool_result", is_error: true, content: [{ type: "text", text: "boom" }, { type: "image", source: {} }] }]),
    user("SUMMARY-TEXT", { isCompactSummary: true }),
    user("sub prompt", { isSidechain: true }),
    asst(null),
    user([{ type: "text", text: "   " }]),
  ]);
  const out = JSON.parse(chunk(f, path.join(d, "o")).stdout);
  assert.equal(out.chunks.length, 1);
  const text = fs.readFileSync(out.chunks[0].path, "utf8");
  assert.match(text, /^L1 \[user\] תמיד לענות בעברית$/m);
  assert.match(text, /^L2 \[assistant\] בסדר$/m);
  assert.match(text, /TOOL Bash: .*…\[\+\d+ chars\]/);
  assert.match(text, /^L3 \[user\] RESULT \(error\): boom$/m);
  assert.match(text, /^L5 \[subagent-user\] sub prompt$/m);
  assert.doesNotMatch(text, /SECRET-THOUGHT|SUMMARY-TEXT/);
  assert.doesNotMatch(text, /^L[67] /m);
  assert.deepEqual([out.chunks[0].from, out.chunks[0].to], [1, 5]);
});

test("chunks: every compact boundary starts a new chunk; repeated boundaries make no empty chunks", () => {
  const d = tmp();
  const f = jsonl(d, "s", [user("a"), boundary, boundary, user("b"), boundary, user("c"), boundary]);
  const out = JSON.parse(chunk(f, path.join(d, "o")).stdout);
  assert.deepEqual(out.chunks.map((c) => [c.from, c.to]), [[1, 1], [4, 4], [6, 6]]);
});

test("chunks: split by size, and no chunk passes --max-chars", () => {
  const d = tmp();
  const rows = Array.from({ length: 50 }, (_, k) => user(`msg ${k} ` + "y".repeat(400)));
  const out = JSON.parse(chunk(jsonl(d, "s", rows), path.join(d, "o"), "--max-chars", "2000").stdout);
  assert.ok(out.chunks.length > 5);
  for (const c of out.chunks) assert.ok(fs.readFileSync(c.path, "utf8").length <= 2000 + 1);
  // Nothing lost: every message appears exactly once.
  const all = out.chunks.map((c) => fs.readFileSync(c.path, "utf8")).join("");
  for (let k = 0; k < 50; k++) assert.equal(all.split(`msg ${k} `).length - 1, 1);
});

test("chunks: no line is longer than the Read tool shows (2000 chars)", () => {
  const d = tmp();
  const f = jsonl(d, "s", [user("A".repeat(5000)), asst([{ type: "text", text: "ש".repeat(4000) }])]);
  const out = JSON.parse(chunk(f, path.join(d, "o")).stdout);
  const text = out.chunks.map((c) => fs.readFileSync(c.path, "utf8")).join("");
  for (const l of text.split("\n")) assert.ok(l.length < 2000, `line of ${l.length}`);
  assert.equal((text.match(/A/g) || []).length, 5000);
  assert.equal((text.match(/ש/g) || []).length, 4000);
});

test("chunks: one message bigger than a chunk is split, each part keeps its L number", () => {
  const d = tmp();
  const f = jsonl(d, "s", [user("first"), user("B".repeat(30000)), user("last")]);
  const out = JSON.parse(chunk(f, path.join(d, "o"), "--max-chars", "10000").stdout);
  assert.ok(out.chunks.length >= 4);
  const texts = out.chunks.map((c) => fs.readFileSync(c.path, "utf8"));
  for (const t of texts) assert.ok(t.length <= 10001);
  assert.equal(texts.join("").split("B").length - 1, 30000);
  assert.ok(texts.slice(2).some((t) => t.startsWith("L2 (continued)")));
});

test("chunks: a re-run into the same folder leaves no stale chunks", () => {
  const d = tmp();
  const o = path.join(d, "o");
  const big = Array.from({ length: 30 }, (_, k) => user("z".repeat(400) + k));
  chunk(jsonl(d, "s", big), o, "--max-chars", "2000");
  assert.ok(fs.readdirSync(o).length > 3);
  chunk(jsonl(d, "s", [user("small")]), o);
  assert.deepEqual(fs.readdirSync(o), ["s-chunk-01.txt"]);
});

// ---------- record-learning.sh ----------

const repo = () => {
  const d = tmp();
  spawnSync("git", ["init", "-q", "-b", "work", d]);
  return d;
};
const record = (cwd, flags) => spawnSync("bash", [RECORD, ...flags], { cwd, encoding: "utf8" });
const base = (o = {}) => {
  const v = { source: "user", session: "s1", lines: "L1", quote: "q", learning: "a learning", ...o };
  return Object.entries(v).filter(([, x]) => x !== undefined).flatMap(([k, x]) => [`--${k}`, x]);
};
const files = (d) => {
  const dir = path.join(d, ".claude/learnings");
  return fs.existsSync(dir) ? fs.readdirSync(dir).sort() : [];
};
const read = (d, f) => fs.readFileSync(path.join(d, ".claude/learnings", f), "utf8");

test("record: writes one file with frontmatter, learning and quote", () => {
  const d = repo();
  const r = record(d, base({ lines: "L120-L134", quote: "always one question", learning: "Ask one question at a time." }));
  assert.equal(r.status, 0, r.stderr);
  const [f] = files(d);
  assert.match(f, /^\d{4}-\d{2}-\d{2}-ask-one-question-at-a-time\.md$/);
  const t = read(d, f);
  assert.match(t, /^---\nsource: user\nevidence: s1 main L120-L134\ndate: .+Z\nrepo: .+\nbranch: work\n---\n\nAsk one question at a time\.\n\n> always one question\n$/);
});

test("record: refuses missing, empty or whitespace-only evidence", () => {
  const d = repo();
  for (const k of ["source", "session", "lines", "quote", "learning"]) {
    assert.equal(record(d, base({ [k]: undefined })).status, 2, `without ${k}`);
    assert.equal(record(d, base({ [k]: "  \n " })).status, 2, `blank ${k}`);
  }
  assert.deepEqual(files(d), []);
});

test("record: a flag without a value is a clear error", () => {
  const r = record(repo(), ["--source", "user", "--lines"]);
  assert.equal(r.status, 2);
  assert.match(r.stderr, /--lines needs a value/);
});

test("record: rejects an unknown source or flag", () => {
  const d = repo();
  assert.equal(record(d, base({ source: "agent" })).status, 2);
  assert.equal(record(d, [...base(), "--nope", "x"]).status, 2);
});

test("record: same session, transcript and quote is skipped (exit 3), even with other lines or wording", () => {
  const d = repo();
  assert.equal(record(d, base({ quote: 'grep "$HOME" `ls` [a-z]* \\n' })).status, 0);
  const r = record(d, base({ lines: "L9", quote: 'grep "$HOME" `ls` [a-z]* \\n', learning: "reworded" }));
  assert.equal(r.status, 3);
  assert.equal(files(d).length, 1);
});

test("record: two learnings from one message (different quotes) are both kept", () => {
  const d = repo();
  assert.equal(record(d, base({ quote: "part one", learning: "first" })).status, 0);
  assert.equal(record(d, base({ quote: "part two", learning: "second" })).status, 0);
  assert.equal(files(d).length, 2);
});

test("record: the same quote from another transcript or session is a different learning", () => {
  const d = repo();
  assert.equal(record(d, base()).status, 0);
  assert.equal(record(d, [...base(), "--transcript", "agent-abc"]).status, 0);
  assert.equal(record(d, base({ session: "s2" })).status, 0);
  assert.equal(files(d).length, 3);
  assert.match(read(d, files(d).find((f) => read(d, f).includes("agent-abc"))), /evidence: s1 agent-abc L1/);
});

test("record: a multi-line quote is stored on one line and still deduped", () => {
  const d = repo();
  assert.equal(record(d, base({ quote: "a\nb" })).status, 0);
  assert.match(read(d, files(d)[0]), /^> a b$/m);
  assert.equal(record(d, base({ quote: "a\nb", learning: "other words" })).status, 3);
});

test("record: Hebrew learnings get distinct file names and keep their text", () => {
  const d = repo();
  assert.equal(record(d, base({ quote: "תמיד", learning: "שאלה אחת בכל פעם" })).status, 0);
  assert.equal(record(d, base({ quote: "עוד", learning: "לימוד אחר" })).status, 0);
  const fs2 = files(d);
  assert.equal(fs2.length, 2);
  for (const f of fs2) assert.match(f, /-learning-\d+\.md$/);
  assert.notEqual(fs2[0], fs2[1]);
  assert.ok(fs2.some((f) => read(d, f).includes("שאלה אחת בכל פעם\n\n> תמיד")));
});

test("record: same slug on the same day gets -2", () => {
  const d = repo();
  record(d, base({ quote: "x1" }));
  record(d, base({ quote: "x2" }));
  assert.deepEqual(files(d).map((f) => f.replace(/^\d{4}-\d{2}-\d{2}-/, "")), ["a-learning-2.md", "a-learning.md"]);
});

test("record: text that looks like options or shell is written literally", () => {
  const d = repo();
  assert.equal(record(d, base({ learning: "-n", quote: "-e $(whoami) `id`" })).status, 0);
  const t = read(d, files(d)[0]);
  assert.match(t, /\n-n\n\n> -e \$\(whoami\) `id`\n$/);
});

test("record: works outside a git repo, with branch (none)", () => {
  const d = tmp();
  assert.equal(record(d, base()).status, 0);
  assert.match(read(d, files(d)[0]), /branch: \(none\)/);
});

test("record: from a subfolder, writes at the repo root", () => {
  const d = repo();
  fs.mkdirSync(path.join(d, "src/deep"), { recursive: true });
  assert.equal(record(path.join(d, "src/deep"), base()).status, 0);
  assert.equal(files(d).length, 1);
});
