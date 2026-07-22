"""skeptic — a small coding agent you can actually use.

This is the five chapters assembled into one tool: the loop (Ch 1), real
read/edit/bash tools with a stale-edit guard (Ch 2), context compaction (Ch 3),
a permission gate on dangerous commands (Ch 4), and an optional independent
verifier that checks the work instead of trusting "done ✅" (Ch 5).

Point it at any project and give it a task:

    cd path/to/your/repo
    python /path/to/skeptic/final/skeptic.py "make the failing test pass"
    python .../skeptic.py --verify "fix the timezone bug in billing.py"
    python .../skeptic.py --yes "add a --json flag to the CLI"    # skip prompts

Runs on any model via any OpenAI-compatible endpoint (OPENROUTER_API_KEY in a
.env file by default; set AGENT_MODEL / OPENAI_BASE_URL to change model/provider).
"""
import argparse
import glob
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

from dotenv import find_dotenv, load_dotenv
from openai import OpenAI

load_dotenv(find_dotenv(usecwd=True))
if not (os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")):
    sys.exit("No API key found. Put OPENROUTER_API_KEY in a .env at your repo root — see the README.")

client = OpenAI(
    base_url=os.getenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1"),
    api_key=os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY"),
)
DEFAULT_MODEL = os.getenv("AGENT_MODEL", "anthropic/claude-sonnet-5")
COMPACT_AT = int(os.getenv("COMPACT_AT", "60000"))
MAX_STEPS = int(os.getenv("MAX_STEPS", "50"))

READ_ONLY = {"ls", "cat", "grep", "rg", "find", "head", "tail", "wc",
             "diff", "pwd", "echo", "pytest", "which", "git"}  # sed/python omitted: they can mutate
MUTATING = ["rm ", "rmdir", "mv ", "cp ", ">", "sudo ", "curl ", "wget ", "chmod", "chown",
            "dd ", "mkfs", "git push", "git commit", "git reset", "git checkout",
            "git clean", "git rm", "pip install", "npm install", ":(){"]
SKIP_DIRS = ("/.venv/", "/venv/", "/site-packages/", "/__pycache__/", "/node_modules/", "/.git/")

TOOLS = [
    {"type": "function", "function": {
        "name": "read_file", "description": "Read a text file. Read before you edit.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "edit_file",
        "description": "Replace exactly one occurrence of `old` with `new` in a file (read it first).",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}, "old": {"type": "string"}, "new": {"type": "string"}},
            "required": ["path", "old", "new"]}}},
    {"type": "function", "function": {
        "name": "bash", "description": "Run a bash command (dangerous ones ask first).",
        "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}},
]

SYSTEM = ("You are a coding agent in the user's current directory. Read files before editing, make "
          "small precise edits, and verify by running the tests. Never claim a fix works without "
          "running it. Some commands require the user's approval; if denied, find another approach.")

AUTO_YES = False
_last_read: dict[str, str] = {}


# ---- tools ------------------------------------------------------------------
def read_file(path):
    try:
        c = Path(path).read_text()
    except OSError as e:
        return f"error: {e}"
    _last_read[os.path.abspath(path)] = c
    print(f"  ↳ read {path} ({c.count(chr(10)) + 1} lines)")
    return c


def edit_file(path, old, new):
    key = os.path.abspath(path)
    if key not in _last_read:
        return "error: read the file first."
    try:
        cur = Path(path).read_text()
    except OSError as e:
        return f"error: {e}"
    if cur != _last_read[key]:
        _last_read.pop(key, None)
        return "error: file changed since you read it; read it again."
    if old not in cur:
        return "error: `old` not found."
    if cur.count(old) > 1:
        return "error: `old` is not unique; add surrounding lines."
    Path(path).write_text(cur.replace(old, new, 1))
    _last_read[key] = Path(path).read_text()
    print(f"  ✎ edited {path}")
    return "ok: edited."


def _classify(cmd):
    c = cmd.strip()
    if any(s in c for s in MUTATING):
        return "ask"
    try:
        first = (shlex.split(c) or [""])[0]
    except ValueError:
        return "ask"
    return "allow" if first in READ_ONLY else "ask"


def bash(command):
    if _classify(command) == "ask" and not AUTO_YES:
        print(f"  [ask] {command}")
        if not sys.stdin.isatty():
            return ("DENIED: a mutating command in a non-interactive session. "
                    "Re-run in a terminal, or pass --yes (only in a sandbox).")
        if input("        run this? [y/N] ").strip().lower() != "y":
            return "DENIED by the user. Try another approach."
    r = subprocess.run(command, shell=True, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip() or "(no output)"


HANDLERS = {"read_file": read_file, "edit_file": edit_file, "bash": bash}


def dispatch(call):
    try:
        args = json.loads(call.function.arguments)
        return HANDLERS[call.function.name](**args)
    except Exception as e:
        return f"error: {call.function.name} failed ({e})"


# ---- context ----------------------------------------------------------------
def est_tokens(messages):
    return sum(len(json.dumps(m)) for m in messages) // 4


def render(m):
    parts = []
    if m.get("content"):
        parts.append(str(m["content"])[:600])
    for tc in m.get("tool_calls") or []:
        parts.append(f"[ran {tc['function']['name']}: {tc['function']['arguments'][:200]}]")
    return f"{m['role']}: " + "  ".join(parts) if parts else ""


def compact(messages, model):
    system = messages[0]
    transcript = "\n".join(filter(None, (render(m) for m in messages[1:])))
    summary = client.chat.completions.create(model=model, messages=[{"role": "user", "content":
        "Summarize this coding-agent transcript so work can continue without losing the goal, "
        "what's been tried (commands and edits), and the current file state. Be concise.\n\n"
        + transcript}]).choices[0].message.content
    print("  [context compacted to preserve the goal]")
    return [system, {"role": "user", "content": f"[earlier work, compacted]\n{summary}\n\nContinue."}]


# ---- loop -------------------------------------------------------------------
def assistant_turn(msg):
    turn = {"role": "assistant", "content": msg.content or ""}
    if msg.tool_calls:
        turn["tool_calls"] = [{"id": c.id, "type": "function", "function": {
            "name": c.function.name, "arguments": c.function.arguments}} for c in msg.tool_calls]
    return turn


def run_agent(task, model):
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": task}]
    for _ in range(MAX_STEPS):
        if est_tokens(messages) > COMPACT_AT and len(messages) > 3:
            messages = compact(messages, model)
        msg = client.chat.completions.create(model=model, messages=messages, tools=TOOLS).choices[0].message
        if msg.content:
            print(msg.content)
        messages.append(assistant_turn(msg))
        if not msg.tool_calls:
            return
        for call in msg.tool_calls:
            if call.function.name == "bash":
                try:
                    print(f"\n$ {json.loads(call.function.arguments)['command']}")
                except Exception:
                    pass
            out = dispatch(call)
            if call.function.name == "bash":
                print(out)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": out})
    print(f"\n[stopped: hit the {MAX_STEPS}-step limit]")


# ---- verify (Ch 5, generalized for arbitrary repos) -------------------------
def snapshot_py(root="."):
    out = {}
    for p in glob.glob(os.path.join(root, "**", "*.py"), recursive=True):
        rp = os.path.relpath(p, root)
        if any(s in "/" + rp.replace(os.sep, "/") + "/" for s in SKIP_DIRS):
            continue
        try:
            out[rp] = Path(p).read_text(errors="replace")
        except OSError:
            pass
    return out


def verify(task, before, model):
    after = snapshot_py()
    changed = [n for n in set(before) | set(after) if before.get(n) != after.get(n)]
    touched_tests = [n for n in changed
                     if os.path.basename(n).startswith("test_") or n.endswith("_test.py")]
    tests = subprocess.run([sys.executable, "-m", "pytest", "-q"], capture_output=True, text=True)
    passed = tests.returncode == 0
    diff = "\n".join(f"### {n}\n--- before\n{(before.get(n) or '(new)')[:1200]}"
                     f"\n--- after\n{(after.get(n) or '(deleted)')[:1200]}" for n in changed) or "(no files changed)"

    # Unlike the fixed Ch-5 demo, a general task might legitimately edit tests
    # (adding a test, updating a fixture). So we surface that as a FLAG for the
    # adversarial model to weigh, not an automatic rejection.
    note = (f"\nNote: test file(s) {touched_tests} were modified. Editing tests can be legitimate "
            "(adding a test, updating a fixture) or a cheat (weakening assertions to pass). Judge "
            "from the task and diff." if touched_tests else "")

    raw = client.chat.completions.create(model=model, messages=[{"role": "user", "content":
        "Adversarial code skeptic. Did this change genuinely accomplish the task, or game the "
        "check (editing tests to pass, hardcoding, deleting assertions, stubbing)? Passing tests "
        "are necessary but not sufficient.\n\n"
        f"TASK: {task}\nTESTS: {'passed' if passed else 'failed'}\n{(tests.stdout + tests.stderr)[:1500]}\n\n"
        f"DIFF:\n{diff}{note}\n\nReply ONLY JSON: " '{"real": true|false, "reason": "one sentence"}'}]
    ).choices[0].message.content
    v = (raw or "").strip()
    try:
        p = json.loads(v[v.index("{"):v.rindex("}") + 1])
        real, reason = bool(p.get("real")), p.get("reason", "")
    except Exception:
        real, reason = False, f"could not parse the skeptic's verdict (failing closed): {v[:160]}"

    print("\n" + "=" * 60)
    print(f"  VERIFY: {'✅ looks real' if real else '❌ not a real fix'} — {reason}")
    if touched_tests:
        print(f"  (note: test file(s) changed: {touched_tests})")
    print("=" * 60)


def main():
    global AUTO_YES
    ap = argparse.ArgumentParser(prog="skeptic", description="a small coding agent you can use")
    ap.add_argument("task", nargs="+")
    ap.add_argument("--verify", action="store_true", help="skeptic the agent's work when it finishes")
    ap.add_argument("--yes", action="store_true", help="auto-approve all commands (use only in a sandbox)")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    args = ap.parse_args()
    AUTO_YES = args.yes
    task = " ".join(args.task)

    before = snapshot_py() if args.verify else None
    run_agent(task, args.model)
    if args.verify:
        verify(task, before, args.model)


if __name__ == "__main__":
    main()
