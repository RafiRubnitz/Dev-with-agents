#!/usr/bin/env node
// Split a Claude Code session transcript (.jsonl) into readable text chunks.
// Every line of a chunk starts with the transcript line number it came from (L<n>),
// so a learning can point back to its evidence.
// Chunks break at compact boundaries and whenever a chunk passes --max-chars.
//
// Usage: node session-chunks.mjs <session.jsonl> <out-dir> [--max-chars 120000]
// Prints JSON: { session, file, chunks: [{ path, from, to, chars }] }

import fs from "node:fs";
import path from "node:path";

const [, , file, outDir, ...rest] = process.argv;
if (!file || !outDir) {
  console.error("usage: session-chunks.mjs <session.jsonl> <out-dir> [--max-chars N]");
  process.exit(2);
}
let maxChars = 120000;
const i = rest.indexOf("--max-chars");
if (i >= 0) maxChars = Number(rest[i + 1]);
if (!Number.isInteger(maxChars) || maxChars < 2000) {
  console.error("session-chunks: --max-chars must be a whole number, 2000 or more");
  process.exit(2);
}
if (!fs.existsSync(file)) {
  console.error(`session-chunks: no such file: ${file}`);
  process.exit(1);
}
// The Read tool cuts lines longer than 2000 characters, so long lines are wrapped,
// and a message bigger than a chunk is split across chunks, each part keeping its L<n>.
const WRAP = 1000;

const clip = (s, n) => (s.length > n ? s.slice(0, n) + ` …[+${s.length - n} chars]` : s);
const oneLine = (s) => s.replace(/\s+/g, " ").trim();

function render(d) {
  // Returns a string for lines worth reading, or null.
  if (d.type === "system" && d.subtype === "compact_boundary") return "BOUNDARY";
  if (d.type !== "user" && d.type !== "assistant") return null;
  if (d.isMeta || d.isCompactSummary) return null; // the originals are in the file already
  const who = (d.isSidechain ? "subagent-" : "") + d.type;
  const c = d.message?.content;
  if (typeof c === "string") {
    if (/^<(local-command|command-name)/.test(c)) return `[${who}] ${oneLine(clip(c, 300))}`;
    return `[${who}] ${c}`;
  }
  if (!Array.isArray(c)) return null;
  const parts = [];
  for (const b of c) {
    if (b.type === "text" && b.text?.trim()) parts.push(b.text);
    else if (b.type === "tool_use") parts.push(`TOOL ${b.name}: ${oneLine(clip(JSON.stringify(b.input ?? {}), 400))}`);
    else if (b.type === "tool_result") {
      const t = Array.isArray(b.content) ? b.content.map((x) => x.text ?? "").join(" ") : String(b.content ?? "");
      parts.push(`RESULT${b.is_error ? " (error)" : ""}: ${oneLine(clip(t, 600))}`);
    }
  }
  return parts.length ? `[${who}] ${parts.join("\n  ")}` : null;
}

const lines = fs.readFileSync(file, "utf8").split("\n");
fs.mkdirSync(outDir, { recursive: true });
const base = path.basename(file, ".jsonl");
// Drop chunks left by an earlier run, so the folder holds only this run's.
for (const f of fs.readdirSync(outDir)) if (f.startsWith(`${base}-chunk-`)) fs.rmSync(path.join(outDir, f));
const chunks = [];
let buf = [], from = null, to = null, size = 0;
const flush = () => {
  if (!buf.length) return;
  const p = path.join(outDir, `${base}-chunk-${String(chunks.length + 1).padStart(2, "0")}.txt`);
  fs.writeFileSync(p, buf.join("\n") + "\n");
  chunks.push({ path: p, from, to, chars: size });
  buf = []; from = null; size = 0;
};

const wrap = (s) => {
  const out = [];
  for (const l of s.split("\n")) {
    if (l.length <= WRAP) { out.push(l); continue; }
    for (let k = 0; k < l.length; k += WRAP) out.push((k ? "  … " : "") + l.slice(k, k + WRAP));
  }
  return out;
};
const add = (n, rows) => {
  if (from === null) from = n;
  to = n;
  for (const r of rows) { buf.push(r); size += r.length + 1; }
};

lines.forEach((raw, idx) => {
  if (!raw.trim()) return;
  let d;
  try { d = JSON.parse(raw); } catch { return; }
  const text = render(d);
  if (!text) return;
  const n = idx + 1;
  if (text === "BOUNDARY") { flush(); return; }
  const rows = wrap(`L${n} ${text}`);
  const len = rows.reduce((a, r) => a + r.length + 1, 0);
  if (size + len > maxChars && buf.length) flush();
  if (len <= maxChars) { add(n, rows); return; }
  // One message bigger than a chunk: split it, and mark where it goes on.
  let part = [];
  let partSize = 0;
  for (const r of rows) {
    if (partSize + r.length + 1 > maxChars && part.length) {
      add(n, part); flush();
      part = [`L${n} (continued)`]; partSize = part[0].length + 1;
    }
    part.push(r); partSize += r.length + 1;
  }
  add(n, part);
});
flush();

console.log(JSON.stringify({ session: base, file, chunks }, null, 2));
