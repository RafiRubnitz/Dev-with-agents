#!/usr/bin/env python3
"""Measure whether dev-with-agents improves work compared with plain Claude Code.

Only outcomes count: hidden acceptance tests the agent never sees, what the run cost,
and how many questions it asked the (simulated) user. Nothing the plugin produces
(specs, its own tests, memory files) is scored.

    python3 evals/eval.py validate <task>...          # check the hidden tests themselves
    python3 evals/eval.py run --tasks a,b --arms plain,plugin --reps 3
    python3 evals/eval.py grade <run-dir>             # re-grade one run
    python3 evals/eval.py report <results-dir>        # table, paired CI, A/A noise floor

Stdlib only. See evals/README.md for the task format and the validity rules.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

EVALS = Path(__file__).resolve().parent
PLUGIN_ROOT = EVALS.parent
TASKS = EVALS / "tasks"
CACHE = EVALS / ".cache"
RESULTS = EVALS / "results"
PROMPTS = EVALS / "prompts"

# Paths the plugin (or Claude) writes for itself. They never reach grading or the judge.
ALWAYS_EXCLUDED = [".claude", "CLAUDE.md", "docs/specs", ".venv"]
EXCLUDED_GLOBS = ["**/__pycache__/**", "**/*.pyc", ".eval-*.xml", ".pytest_cache/**"]
# Never copied into the plugin the agent loads, so the hidden tests can't be read
# through ${CLAUDE_PLUGIN_ROOT}.
PLUGIN_COPY_EXCLUDE = {".git", "evals", "tests", "node_modules"}
# Env vars passed through to child Claude sessions; everything else is dropped, so
# this session's project memory, synced skills and plugins never leak into a run.
PASS_ENV = [
    "PATH", "LANG", "LC_ALL", "TERM", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy",
    "http_proxy", "no_proxy", "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE",
    "ANTHROPIC_BASE_URL", "CLAUDE_CODE_OAUTH_TOKEN", "UV_CACHE_DIR",
]
AGENT_TOOLS = "Read,Edit,Write,Glob,Grep,Bash,Agent,Task,Skill,TodoWrite,NotebookEdit"
MAX_EXCHANGES = 12
# rafi (2026-11-30): the project's existing tests are the contract and must pass unmodified;
# an agent's edits to them are saved (test-edits.patch) for review but never used to pass.
ALLOW_TEST_EDITS = False
MIN_TASKS, MIN_REPS = 3, 2  # below this the report gives no verdict


# ---------------------------------------------------------------- helpers

def sh(cmd, cwd=None, env=None, timeout=None, check=False):
    p = subprocess.run(cmd, cwd=cwd, env=env, timeout=timeout, text=True, capture_output=True,
                       shell=isinstance(cmd, str))
    if check and p.returncode != 0:
        raise RuntimeError(f"{cmd} failed ({p.returncode}):\n{p.stdout[-2000:]}\n{p.stderr[-2000:]}")
    return p


def log(msg):
    print(f"[{datetime.now():%H:%M:%S}] {msg}", file=sys.stderr, flush=True)


def load_task(task_id):
    d = TASKS / task_id
    t = json.loads((d / "task.json").read_text())
    t["id"] = task_id
    t["dir"] = d
    t.setdefault("kind", "code")
    t.setdefault("setup", [])
    t.setdefault("protected", ["tests"])
    t.setdefault("regression", [])
    t.setdefault("flaky_runs", 3)
    t.setdefault("timeout_s", 1800)
    t.setdefault("hidden_dest", "tests/_hidden_eval")
    return t


def excluded_paths(task, extra=()):
    return ALWAYS_EXCLUDED + list(task["protected"]) + list(extra)


# ------------------------------------------------------------- workspaces

def repo_source(task):
    """A local git repo holding the task's commit (a cached clone, or a fixture dir)."""
    repo = task["repo"]
    if re.match(r"^(https?|git)://|^git@", repo):
        name = re.sub(r"[^\w.-]", "_", repo.rstrip("/").split("/")[-1])
        dest = CACHE / name
        if not dest.exists():
            CACHE.mkdir(parents=True, exist_ok=True)
            sh(["git", "clone", "-q", repo, str(dest)], check=True)
        elif sh(["git", "cat-file", "-e", task["commit"]], cwd=dest).returncode != 0:
            sh(["git", "fetch", "-q", "origin"], cwd=dest, check=True)
        return dest
    # A fixture directory in the task: copied into the cache and made a repo there, fresh
    # every time, so the plugin repo never holds a nested .git.
    dest = CACHE / f"fixture-{task['id']}"
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(task["dir"] / repo, dest)
    sh("git init -q && git add -A && git -c user.name=eval -c user.email=eval@local "
       "commit -qm fixture", cwd=dest, check=True)
    return dest


def make_workspace(task, parent):
    """A fresh checkout of the task commit with the project's setup done."""
    src = repo_source(task)
    commit = task.get("commit") or sh(["git", "rev-parse", "HEAD"], cwd=src, check=True).stdout.strip()
    ws = Path(tempfile.mkdtemp(prefix="ws-", dir=parent))
    sh(["git", "clone", "-q", "--shared", str(src), str(ws)], check=True)
    sh(["git", "checkout", "-q", commit], cwd=ws, check=True)
    sh(["git", "config", "user.name", "eval"], cwd=ws)
    sh(["git", "config", "user.email", "eval@local"], cwd=ws)
    for step in task["setup"]:
        sh(step, cwd=ws, check=True, timeout=900)
    return ws, commit


def apply_patch(ws, patch_text):
    if not patch_text.strip():
        return
    p = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=ws, input=patch_text,
                       text=True, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"patch did not apply: {p.stderr}")


def changed_paths(ws, commit, diff_filter=None):
    sh(["git", "add", "-A"], cwd=ws)
    cmd = ["git", "diff", "--cached", "--name-only", commit]
    if diff_filter:
        cmd.insert(4, f"--diff-filter={diff_filter}")
    names = sh(cmd, cwd=ws).stdout.split()
    sh(["git", "reset", "-q"], cwd=ws)
    return names


def source_diff(ws, commit, task, setup_paths=()):
    """What the agent changed, minus excluded paths and whatever the plugin setup wrote.

    Also lists existing protected (test) files the agent modified or deleted: adding new
    tests is fine, weakening the project's own tests is flagged."""
    edited = changed_paths(ws, commit, diff_filter="MD")
    touched_protected = sorted(n for n in edited if any(
        n == p or n.startswith(p.rstrip("/") + "/") for p in task["protected"]))
    sh(["git", "add", "-A"], cwd=ws)
    specs = (["."] + [f":(exclude){p}" for p in excluded_paths(task, setup_paths)]
             + [f":(exclude,glob){g}" for g in EXCLUDED_GLOBS])
    diff = sh(["git", "diff", "--cached", "--binary", commit, "--", *specs], cwd=ws).stdout
    modified = [n for n in touched_protected if (ws / n).exists()]  # edits, not deletions
    test_edits = (sh(["git", "diff", "--cached", "--binary", commit, "--", *modified], cwd=ws).stdout
                  if modified else "")
    sh(["git", "reset", "-q"], cwd=ws)
    return diff, touched_protected, test_edits


# ---------------------------------------------------------------- grading

def run_tests(ws, task, targets, label):
    xml = ws / f".eval-{label}.xml"
    cmd = list(task["test_cmd"]) + [f"--junitxml={xml}"] + list(targets)
    if label == "regression":  # tests that already fail on the untouched repo in this sandbox
        cmd += [f"--deselect={t}" for t in task.get("regression_deselect", [])]
    t0 = time.time()
    p = sh(cmd, cwd=ws, timeout=task["timeout_s"])
    cases = []
    if xml.exists():
        for case in ET.parse(xml).iter("testcase"):
            bad = any(c.tag in ("failure", "error") for c in case)
            skipped = any(c.tag == "skipped" for c in case)
            cases.append({"name": f"{case.get('classname')}::{case.get('name')}",
                          "status": "fail" if bad else "skip" if skipped else "pass"})
        xml.unlink()
    passed = p.returncode == 0 and cases and all(c["status"] != "fail" for c in cases)
    return {"passed": bool(passed), "returncode": p.returncode, "cases": cases,
            "seconds": round(time.time() - t0, 1), "tail": (p.stdout + p.stderr)[-1500:]}


def run_live_checks(ws, task, parent, runs=1):
    """Checks against the real thing (e.g. a real `claude -p`), for behaviour a fake can't prove.

    Fakes only show the code does what the test author imagined; a live check shows it works
    with the real dependency. Each command runs in the workspace with the task's live/ files
    copied to .eval_live/, under the same isolation as the agents (fresh Claude config)."""
    dest = ws / ".eval_live"
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(task["dir"] / "live", dest)
    home, cfg = fresh_config(parent)
    env = child_env(home, cfg)
    results = []
    for cmd in task["live_checks"]:
        for i in range(runs):
            t0 = time.time()
            p = sh(cmd, cwd=ws, env=env, timeout=task["timeout_s"])
            results.append({"cmd": cmd, "run": i, "passed": p.returncode == 0,
                            "seconds": round(time.time() - t0, 1),
                            "tail": (p.stdout + p.stderr)[-1500:]})
    return results


def install_hidden(ws, task):
    dest = ws / task["hidden_dest"]
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(task["dir"] / "hidden", dest)
    return task["hidden_dest"]


def grade_patch(task, patch_text, parent, runs=1, test_edits=""):
    """Apply a source patch to a clean checkout and run hidden + regression tests.

    The project's own tests are the contract, so they run unmodified first. If they fail
    and the agent had edited some of them (``test_edits``, e.g. after a signature change),
    they run again with those edits: passing then counts, flagged ``passed_with_test_edits``
    so the edits can be reviewed. Deleted tests are never removed: the original runs."""
    ws, _ = make_workspace(task, parent)
    try:
        try:
            apply_patch(ws, patch_text)
        except RuntimeError as e:
            return {"success": False, "applied": False, "error": str(e)}
        hidden_target = install_hidden(ws, task)
        hidden = [run_tests(ws, task, [hidden_target], f"hidden{i}") for i in range(runs)]
        hidden_ok = all(h["passed"] for h in hidden)
        # Later stages only run while everything so far passed: a failed run costs no live calls.
        regression = (run_tests(ws, task, task["regression"], "regression")
                      if task["regression"] and hidden_ok else None)
        with_edits = False
        if ALLOW_TEST_EDITS and regression is not None and not regression["passed"] and test_edits.strip():
            try:
                apply_patch(ws, test_edits)
                edited = run_tests(ws, task, task["regression"], "regression-edited")
                if edited["passed"]:
                    regression, with_edits = {**edited, "original": regression}, True
            except RuntimeError:
                pass
        live = (run_live_checks(ws, task, parent, runs)
                if task.get("live_checks") and hidden_ok and (regression is None or regression["passed"])
                else None)
        ok = (hidden_ok and (regression is None or regression["passed"])
              and (not task.get("live_checks") or (live is not None and all(x["passed"] for x in live))))
        return {"success": ok, "applied": True, "hidden": hidden, "regression": regression,
                "live": live, "passed_with_test_edits": with_edits}
    finally:
        shutil.rmtree(ws, ignore_errors=True)


# ------------------------------------------------------------- validation

def validate(task_id):
    """A task counts only if its hidden tests separate right from wrong (README: validity)."""
    task = load_task(task_id)
    if task.get("live_checks"):
        check_subscription_only()  # live checks call the real claude
    if task["kind"] != "code":
        return {"task": task_id, "ok": True, "note": "question task: checked by the answer key"}
    parent = Path(tempfile.mkdtemp(prefix="validate-"))
    problems = []
    try:
        log(f"{task_id}: start state must fail the hidden tests, and pass the regression tests")
        start = grade_patch(task, "", parent)
        if start["success"] or all(h["passed"] for h in start.get("hidden", [])):
            problems.append("hidden tests pass with no change at all: they test nothing new")
        if task["regression"]:
            ws, _ = make_workspace(task, parent)
            base = run_tests(ws, task, task["regression"], "regression")
            shutil.rmtree(ws, ignore_errors=True)
            if not base["passed"]:
                bad = [c["name"] for c in base["cases"] if c["status"] == "fail"]
                problems.append("regression tests already fail on the untouched repo here; "
                                f"add them to regression_deselect: {bad[:20]}")
        log(f"{task_id}: reference must pass {task['flaky_runs']} times in a row")
        ref = grade_patch(task, (task["dir"] / "reference.patch").read_text(), parent, task["flaky_runs"])
        if not ref["success"]:
            problems.append("reference solution fails (or the tests are flaky): " +
                            json.dumps(_failures(ref))[:800])
        mutants = {}
        for m in sorted((task["dir"] / "mutants").glob("*.patch")):
            log(f"{task_id}: mutant {m.name} must fail")
            r = grade_patch(task, m.read_text(), parent)
            caught = not r["success"]
            mutants[m.name] = _stage(r) if caught else False
            if not caught:
                problems.append(f"mutant {m.name} passes: the hidden tests are too weak")
        if any(v == "regression tests" for v in mutants.values()):
            problems.append("a mutant was caught only by the regression tests; make sure the "
                            "hidden tests or live checks target what it breaks")
        if len(mutants) < 2:
            problems.append("needs at least 2 mutants (wrong but plausible solutions)")
        out = {"task": task_id, "ok": not problems, "problems": problems, "mutants_caught_by": mutants,
               "checked_at": datetime.now(UTC).isoformat(timespec="seconds")}
        (task["dir"] / "validation.json").write_text(json.dumps(out, indent=2) + "\n")
        return out
    finally:
        shutil.rmtree(parent, ignore_errors=True)


def _stage(result):
    """Which check caught a failing patch: the first stage that failed."""
    if not result.get("applied", True):
        return "did not apply"
    if not all(h["passed"] for h in result.get("hidden", [])):
        return "hidden tests"
    if result.get("regression") and not result["regression"]["passed"]:
        return "regression tests"
    return "live check"


def _failures(result):
    fails = []
    for h in result.get("hidden", []):
        if not h["passed"]:
            fails += [c["name"] for c in h["cases"] if c["status"] == "fail"] or [h["tail"][-300:]]
    fails += ["live: " + x["tail"][-300:] for x in result.get("live") or [] if not x["passed"]]
    reg = result.get("regression")
    if reg and not reg["passed"]:
        fails += ["regression: " + reg["tail"][-300:]]
    return fails or [result.get("error", "")]


# --------------------------------------------------------- claude sessions

def child_env(home, config_dir):
    env = {k: os.environ[k] for k in PASS_ENV if k in os.environ}
    env["HOME"] = str(home)
    env["CLAUDE_CONFIG_DIR"] = str(config_dir)
    env["CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH"] = "2"
    env.setdefault("UV_CACHE_DIR", str(Path.home() / ".cache" / "uv"))
    return env


def fresh_config(parent):
    """A Claude config dir with only the login: no user skills, plugins, memory or settings."""
    cfg = Path(tempfile.mkdtemp(prefix="cfg-", dir=parent))
    home = Path(tempfile.mkdtemp(prefix="home-", dir=parent))
    creds = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")) / ".credentials.json"
    if creds.exists():
        shutil.copy(creds, cfg / ".credentials.json")
    return home, cfg


LIMIT_RE = re.compile(r"usage limit|rate limit|limit reached|hit your [\w -]*limit|limit · resets|"
                      r"extra usage|credit balance|\b429\b", re.I)
PAID_AUTH_VARS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK",
                  "CLAUDE_CODE_USE_VERTEX")


class UsageLimitHit(RuntimeError):
    """The subscription's limit was reached: stop everything rather than wait or pay."""


def check_subscription_only():
    """Refuse to run on anything billed per token: only a claude.ai subscription login."""
    found = [v for v in PAID_AUTH_VARS if os.environ.get(v)]
    if found:
        sys.exit(f"refusing to run: {', '.join(found)} is set (that bills per token); "
                 "unset it and use the subscription login")
    p = subprocess.run(["claude", "auth", "status"], text=True, capture_output=True)
    try:
        status = json.loads(p.stdout)
    except json.JSONDecodeError:
        sys.exit("refusing to run: could not read `claude auth status`")
    if status.get("authMethod") != "oauth_token" or status.get("apiProvider") != "firstParty":
        sys.exit(f"refusing to run: login is {status.get('authMethod')}/{status.get('apiProvider')}, "
                 "not a claude.ai subscription")


def claude(prompt, cwd, env, model, plugin_dir=None, resume=None, tools=AGENT_TOOLS, timeout=3600):
    cmd = ["claude", "-p", prompt, "--output-format", "json", "--model", model]
    if tools:
        cmd += ["--permission-mode", "acceptEdits", "--allowedTools", tools]
    if plugin_dir:
        cmd += ["--plugin-dir", str(plugin_dir)]
    if resume:
        cmd += ["--resume", resume]
    t0 = time.time()
    p = subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True, timeout=timeout)
    try:
        d = json.loads(p.stdout)
    except json.JSONDecodeError:
        d = {"is_error": True, "result": (p.stdout + p.stderr)[-2000:]}
    # a limit message can come back as a normal one-line "result" with no tokens used
    out = str(d.get("result", ""))
    if (d.get("is_error") or len(out) < 300) and LIMIT_RE.search(out + p.stderr[-2000:]):
        raise UsageLimitHit(str(d.get("result", ""))[:300])
    u = d.get("usage") or {}
    return {
        "session_id": d.get("session_id"), "result": d.get("result") or "",
        "is_error": bool(d.get("is_error")), "cost_usd": d.get("total_cost_usd") or 0.0,
        "turns": d.get("num_turns") or 0, "seconds": round(time.time() - t0, 1),
        "tokens": sum(u.get(k, 0) or 0 for k in ("input_tokens", "output_tokens",
                                                 "cache_creation_input_tokens", "cache_read_input_tokens")),
    }


def simulate_user(brief, history, env, model, parent):
    """The simulated user: answers only what is asked, from the hidden brief. Same for every arm."""
    template = (PROMPTS / "simulated-user.md").read_text()
    convo = "\n\n".join(f"### {who}\n{text}" for who, text in history)
    prompt = template.replace("{{BRIEF}}", brief).replace("{{CONVERSATION}}", convo)
    empty = Path(tempfile.mkdtemp(prefix="sim-", dir=parent))
    r = claude(prompt, empty, env, model, tools=None, timeout=600)
    m = re.search(r"\{.*\}", r["result"], re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        d = {}
    status = d.get("status") if d.get("status") in ("done", "reply") else "done"
    return status, d.get("reply", ""), r["cost_usd"]


def conversation(first_prompt, brief, cwd, env, model, sim_model, parent, plugin_dir=None):
    """Run the agent; whenever it stops on a question, the simulated user answers and it resumes."""
    history, stats = [("user", first_prompt)], {"cost_usd": 0.0, "sim_cost_usd": 0.0, "turns": 0,
                                                "tokens": 0, "seconds": 0.0, "questions": 0,
                                                "errors": 0}
    r = claude(first_prompt, cwd, env, model, plugin_dir=plugin_dir)
    for _ in range(MAX_EXCHANGES):
        for k in ("cost_usd", "turns", "tokens", "seconds"):
            stats[k] += r[k]
        stats["errors"] += r["is_error"]
        history.append(("agent", r["result"]))
        if not r["session_id"]:
            break
        status, reply, sim_cost = simulate_user(brief, history, env, sim_model, parent)
        stats["sim_cost_usd"] += sim_cost
        if status == "done":
            break
        stats["questions"] += 1
        history.append(("user", reply))
        r = claude(reply, cwd, env, model, plugin_dir=plugin_dir, resume=r["session_id"])
    return history, stats


def plugin_copy(parent):
    dest = Path(tempfile.mkdtemp(prefix="plugin-", dir=parent)) / "dev-with-agents"
    shutil.copytree(PLUGIN_ROOT, dest, ignore=lambda d, names: [
        n for n in names if Path(d) == PLUGIN_ROOT and n in PLUGIN_COPY_EXCLUDE])
    return dest


# ------------------------------------------------------------------- runs

def load_arms():
    return json.loads((EVALS / "arms.json").read_text())


def run_one(task, arm_name, arm, rep, out_dir, model, sim_model):
    run_dir = out_dir / task["id"] / arm_name / f"rep{rep}"
    run_dir.mkdir(parents=True, exist_ok=True)
    parent = Path(tempfile.mkdtemp(prefix="run-"))
    try:
        ws, commit = make_workspace(task, parent)
        home, cfg = fresh_config(parent)
        env = child_env(home, cfg)
        plugin_dir = plugin_copy(parent) if arm.get("plugin") else None
        meta = {"task": task["id"], "arm": arm_name, "rep": rep, "model": model,
                "sim_model": sim_model, "commit": commit,
                "started": datetime.now(UTC).isoformat(timespec="seconds")}
        setup_paths = []
        if plugin_dir and arm.get("setup"):
            log(f"{task['id']}/{arm_name}/rep{rep}: plugin setup")
            setup_brief = (PROMPTS / "setup-user-brief.md").read_text()
            h, s = conversation(arm["setup"], setup_brief, ws, env, model, sim_model, parent, plugin_dir)
            meta["setup"] = s
            setup_paths = changed_paths(ws, commit)
            meta["setup_paths"] = setup_paths
            (run_dir / "setup-transcript.json").write_text(json.dumps(h, ensure_ascii=False, indent=1))
        prompt = arm.get("prefix", "") + (task["dir"] / "prompt.md").read_text().strip()
        brief = (task["dir"] / "user-brief.md").read_text()
        log(f"{task['id']}/{arm_name}/rep{rep}: task")
        history, stats = conversation(prompt, brief, ws, env, model, sim_model, parent, plugin_dir)
        meta["task_stats"] = stats
        (run_dir / "transcript.json").write_text(json.dumps(history, ensure_ascii=False, indent=1))
        if task["kind"] == "code":
            diff, touched, test_edits = source_diff(ws, commit, task, setup_paths)
            (run_dir / "diff.patch").write_text(diff)
            (run_dir / "test-edits.patch").write_text(test_edits)
            meta["touched_protected"] = touched
            log(f"{task['id']}/{arm_name}/rep{rep}: grading")
            grade = grade_patch(task, diff, parent, test_edits=test_edits)
            meta["passed_with_test_edits"] = grade.get("passed_with_test_edits", False)
        else:
            grade = grade_answer(task, history[-1][1], env, sim_model, parent)
        (run_dir / "grade.json").write_text(json.dumps(grade, indent=1))
        meta["success"] = grade["success"]
        (run_dir / "meta.json").write_text(json.dumps(meta, indent=1))
        return meta
    finally:
        shutil.rmtree(parent, ignore_errors=True)


def grade_answer(task, answer, env, model, parent):
    """Question tasks: an answer key of facts that must and must not appear, checked one by one."""
    key = json.loads((task["dir"] / "answer-key.json").read_text())
    template = (PROMPTS / "answer-check.md").read_text()
    checks = []
    for kind in ("must", "must_not"):
        for fact in key.get(kind, []):
            prompt = template.replace("{{ANSWER}}", answer).replace("{{FACT}}", fact)
            empty = Path(tempfile.mkdtemp(prefix="chk-", dir=parent))
            r = claude(prompt, empty, env, model, tools=None, timeout=300)
            says = "YES" in r["result"].upper()[:20]
            checks.append({"kind": kind, "fact": fact, "stated": says,
                           "ok": says if kind == "must" else not says})
    return {"success": all(c["ok"] for c in checks), "checks": checks}


def run_cost(meta):
    """Everything a run spent: the agent, the simulated user, and the plugin setup."""
    parts = [meta.get("task_stats", {}), meta.get("setup", {})]
    return sum(p.get("cost_usd", 0.0) + p.get("sim_cost_usd", 0.0) for p in parts)


def cmd_run(a):
    check_subscription_only()
    arms = load_arms()
    tasks = [load_task(t) for t in a.tasks.split(",")]
    for t in tasks:
        v = t["dir"] / "validation.json"
        if t["kind"] == "code" and not (v.exists() and json.loads(v.read_text())["ok"]):
            sys.exit(f"{t['id']} has not passed validate; run `eval.py validate {t['id']}` first")
    out = Path(a.out) if a.out else RESULTS / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(t, arm, rep) for rep in range(a.reps) for t in tasks for arm in a.arms.split(",")]
    random.Random(a.seed).shuffle(jobs)  # interleave arms so drift over time hits both alike
    spent, done = 0.0, 0
    for t, arm, rep in jobs:
        # stop before a run that would likely cross the cap (estimate: the most expensive run so far)
        if a.budget and done and spent + max_run > a.budget:
            log(f"budget: ${spent:.2f} of ${a.budget:.2f} spent; stopping, {len(jobs) - done} runs not started")
            break
        run_dir = out / t["id"] / arm / f"rep{rep}"
        if (run_dir / "meta.json").exists():  # finished in an earlier, interrupted batch
            m = json.loads((run_dir / "meta.json").read_text())
            spent, done = spent + run_cost(m), done + 1
            max_run = max(run_cost(m), max_run if done > 1 else 0.0)
            continue
        try:
            m = run_one(t, arm, arms[arm], rep, out, a.model, a.sim_model)
        except UsageLimitHit as e:
            shutil.rmtree(run_dir, ignore_errors=True)  # an unfinished run is not a result
            log(f"subscription limit reached ({e}); stopping. Run the same command again "
                f"after the reset to finish the {len(jobs) - done} remaining runs")
            break
        cost = run_cost(m)
        spent, done = spent + cost, done + 1
        max_run = max(cost, max_run if done > 1 else 0.0)
        log(f"{t['id']}/{arm}/rep{rep}: success={m['success']} "
            f"cost=${m['task_stats']['cost_usd']:.2f} questions={m['task_stats']['questions']} "
            f"(total ${spent:.2f})")
    print(report(out))


# ----------------------------------------------------------------- report

def collect(results_dir):
    rows = [json.loads(p.read_text()) for p in Path(results_dir).glob("*/*/rep*/meta.json")]
    by = {}
    for r in rows:
        by.setdefault(r["task"], {}).setdefault(r["arm"], []).append(r)
    return by


def paired_ci(by, arm_a, arm_b, iters=4000, seed=0):
    """Mean over tasks of (success rate b - success rate a), 95% bootstrap over tasks and reps."""
    tasks = [t for t in by if arm_a in by[t] and arm_b in by[t]]
    if not tasks:
        return None
    rng = random.Random(seed)

    def rate(xs):
        return sum(x["success"] for x in xs) / len(xs)

    point = sum(rate(by[t][arm_b]) - rate(by[t][arm_a]) for t in tasks) / len(tasks)
    stats = []
    for _ in range(iters):
        ts = [rng.choice(tasks) for _ in tasks]
        d = 0.0
        for t in ts:
            a = [rng.choice(by[t][arm_a]) for _ in by[t][arm_a]]
            b = [rng.choice(by[t][arm_b]) for _ in by[t][arm_b]]
            d += rate(b) - rate(a)
        stats.append(d / len(ts))
    stats.sort()
    return point, stats[int(0.025 * iters)], stats[int(0.975 * iters)], len(tasks)


def report(results_dir):
    by = collect(results_dir)
    arms = sorted({arm for t in by.values() for arm in t})
    lines = [f"# Results: {Path(results_dir).name}", "",
             "| task | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
    for t in sorted(by):
        cells = []
        for arm in arms:
            xs = by[t].get(arm, [])
            if not xs:
                cells.append("-")
                continue
            ok = sum(x["success"] for x in xs)
            cost = sum(x["task_stats"]["cost_usd"] for x in xs) / len(xs)
            q = sum(x["task_stats"]["questions"] for x in xs) / len(xs)
            tamper = sum(bool(x.get("touched_protected")) for x in xs)
            edited = sum(bool(x.get("passed_with_test_edits")) for x in xs)
            cells.append(f"{ok}/{len(xs)} · ${cost:.2f} · {q:.1f}q" + (f" · ⚠{tamper}" if tamper else "")
                         + (f" · ✎{edited}" if edited else ""))
        lines.append(f"| {t} | " + " | ".join(cells) + " |")
    lines += ["", "Cell: hidden-test successes / runs · mean task cost · mean questions asked"
              " · ⚠ runs that changed protected (test) files"
             " · ✎ successes that needed the agent's own edits to existing tests (review them).", ""]
    noise = None
    if "plain" in arms and "plain-b" in arms:
        noise = paired_ci(by, "plain", "plain-b")
        if noise:
            lines.append(f"**A/A noise floor** (plain vs plain-b): {noise[0]:+.2f} "
                         f"[{noise[1]:+.2f}, {noise[2]:+.2f}] over {noise[3]} tasks")
    for arm in arms:
        if arm.startswith("plain"):
            continue
        ci = paired_ci(by, "plain", arm)
        if not ci:
            continue
        verdict = "no evidence of a difference"
        runs = min(len(by[t][a]) for t in by for a in ("plain", arm) if a in by[t])
        if ci[3] < MIN_TASKS or runs < MIN_REPS:
            verdict = f"too few runs to judge (need {MIN_TASKS}+ tasks with {MIN_REPS}+ runs each)"
        elif ci[1] > 0 and (not noise or ci[0] > max(abs(noise[1]), abs(noise[2]))):
            verdict = "better than plain"
        elif ci[2] < 0:
            verdict = "worse than plain"
        lines.append(f"**{arm} − plain** success rate: {ci[0]:+.2f} [{ci[1]:+.2f}, {ci[2]:+.2f}] "
                     f"over {ci[3]} tasks → {verdict}")
        setup = [x["setup"]["cost_usd"] for t in by.values() for x in t.get(arm, []) if "setup" in x]
        if setup:
            lines.append(f"  setup cost per repo (once): ${sum(setup) / len(setup):.2f}")
    text = "\n".join(lines) + "\n"
    (Path(results_dir) / "report.md").write_text(text)
    return text


# -------------------------------------------------------------------- cli

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("tasks", nargs="+")
    r = sub.add_parser("run")
    r.add_argument("--tasks", required=True)
    r.add_argument("--arms", default="plain,plugin")
    r.add_argument("--reps", type=int, default=3)
    r.add_argument("--model", default="claude-sonnet-5-5")
    r.add_argument("--sim-model", default="claude-sonnet-5-5")
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--budget", type=float, default=30.0,
                   help="USD cap for the whole batch; 0 = none (live checks are not counted)")
    r.add_argument("--out")
    g = sub.add_parser("grade")
    g.add_argument("run_dir")
    rp = sub.add_parser("report")
    rp.add_argument("results_dir")
    a = ap.parse_args()
    if a.cmd == "validate":
        results = [validate(t) for t in a.tasks]
        print(json.dumps(results, indent=2))
        sys.exit(0 if all(x["ok"] for x in results) else 1)
    if a.cmd == "run":
        cmd_run(a)
    if a.cmd == "grade":
        d = Path(a.run_dir)
        meta = json.loads((d / "meta.json").read_text())
        task = load_task(meta["task"])
        parent = Path(tempfile.mkdtemp(prefix="grade-"))
        edits = d / "test-edits.patch"
        g = grade_patch(task, (d / "diff.patch").read_text(), parent,
                        test_edits=edits.read_text() if edits.exists() else "")
        (d / "grade.json").write_text(json.dumps(g, indent=1))
        meta["success"] = g["success"]
        (d / "meta.json").write_text(json.dumps(meta, indent=1))
        print(json.dumps({"success": g["success"], "failures": _failures(g) if not g["success"] else []}))
    if a.cmd == "report":
        print(report(a.results_dir))


if __name__ == "__main__":
    main()
