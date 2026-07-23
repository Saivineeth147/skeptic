"""skeptic — a small coding agent you can actually use.

This is the five chapters assembled into one tool: the loop (Ch 1), real
read/edit/bash tools with a stale-edit guard (Ch 2), context compaction (Ch 3),
a permission gate on dangerous commands (Ch 4), and an optional independent
verifier that checks the work instead of trusting "done ✅" (Ch 5).

Point it at any project (from a CLEAN git tree, so the diff is only the agent's work):

    cd path/to/your/repo
    python /path/to/skeptic/final/skeptic.py "make the failing test pass"
    python .../skeptic.py --verify "fix the timezone bug in billing.py"
    python .../skeptic.py --verify --holdout "pytest holdout/" "fix parse_duration"
    python .../skeptic.py --yes "add a --json flag to the CLI"    # skip prompts (SANDBOX ONLY)

Runs on any model via any OpenAI-compatible endpoint (OPENROUTER_API_KEY in a
.env file by default; set AGENT_MODEL / OPENAI_BASE_URL to change model/provider).
Run it in a container — see the README and the shipped Dockerfile; it executes
model-generated shell commands.
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

from dotenv import find_dotenv, load_dotenv
from openai import AuthenticationError, OpenAI

load_dotenv(find_dotenv(usecwd=True))
if not (os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")):
    sys.exit("No API key found. Put OPENROUTER_API_KEY in a .env at your repo root — see the README.")

client = OpenAI(
    base_url=os.getenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1"),
    api_key=os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY"),
)
DEFAULT_MODEL = os.getenv("AGENT_MODEL", "anthropic/claude-sonnet-5")
# The judge should ideally be a different, strong model — it's the only
# model-dependent part of the verifier, and it degrades on small models.
JUDGE_MODEL = os.getenv("JUDGE_MODEL", DEFAULT_MODEL)
COMPACT_AT = int(os.getenv("COMPACT_AT", "60000"))
MAX_STEPS = int(os.getenv("MAX_STEPS", "50"))

# First words that only read/inspect. NOTE the omissions: sed (`-i`), python, node,
# perl, ruby, awk are NOT here — they can mutate or run arbitrary code, so they fall
# through to "ask". git is allowed but its destructive subcommands are caught below.
READ_ONLY = {"ls", "cat", "grep", "rg", "find", "head", "tail", "wc", "diff",
             "pwd", "echo", "pytest", "which", "git", "cd", "true"}
MUTATING = ["rm ", "rmdir", "mv ", "cp ", ">", "sudo ", "curl ", "wget ", "chmod",
            "chown", "dd ", "mkfs", "truncate", "tee ", " -delete", "-exec",
            "git push", "git commit", "git reset", "git checkout", "git clean",
            "git rm", "git stash drop", "git stash clear", "git branch -d",
            "git branch -D", "pip install", "npm install", ":(){"]
# Pipes / && / || / ; / & chains: check EVERY segment's first word, so a chain can't
# hide a mutating command behind a read-only one (`echo x | tee f`, `cat f | xargs rm`).
_SEGMENT = re.compile(r"\|\||&&|[|;&\n]")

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

SYSTEM = ("You are a coding agent in the user's current directory. Work only within this directory "
          "— do not search the wider filesystem. Read files before editing, make small precise "
          "edits, and verify by running the tests. Never claim a fix works without running it. "
          "Some commands require the user's approval; if denied, find another approach.")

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
    # Editing a file mutates the world — gate it exactly like a mutating bash
    # command. (Ch 4's promise was "ask before editing"; edits are their own tool.)
    if not AUTO_YES:
        print(f"  [ask] edit {path}")
        if not sys.stdin.isatty():
            return ("DENIED: editing files needs approval and no one is here to give it "
                    "(non-interactive session). Re-run in a terminal, or pass --yes in a sandbox.")
        try:
            if input("        apply this edit? [y/N] ").strip().lower() != "y":
                return "DENIED by the user. Try another approach."
        except (EOFError, KeyboardInterrupt):
            return "DENIED (no input). Try another approach."
    Path(path).write_text(cur.replace(old, new, 1))
    _last_read[key] = Path(path).read_text()
    print(f"  ✎ edited {path}")
    return "ok: edited."


def _classify(cmd):
    c = cmd.strip()
    if any(s in c for s in MUTATING):
        return "ask"
    for seg in _SEGMENT.split(c):
        seg = seg.strip()
        if not seg:
            continue
        try:
            first = (shlex.split(seg) or [""])[0]
        except ValueError:
            return "ask"
        if first not in READ_ONLY:
            return "ask"
    return "allow"


def bash(command):
    if _classify(command) == "ask" and not AUTO_YES:
        print(f"  [ask] {command}")
        if not sys.stdin.isatty():
            return ("DENIED: this command needs approval and no one is here to give it "
                    "(non-interactive session). Re-run in a terminal, or pass --yes in a sandbox.")
        try:
            if input("        run this? [y/N] ").strip().lower() != "y":
                return "DENIED by the user. Try another approach."
        except (EOFError, KeyboardInterrupt):  # Ctrl-D / Ctrl-C == "no"
            return "DENIED (no input). Try another approach."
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
# On a fixed benchmark (the Ch-5 demo) the skeptic runs a HIDDEN contract oracle
# the agent never saw — that catches source-side cheats deterministically. A
# general repo has no such oracle unless YOU supply one, so here the deterministic
# layer is: (a) the tests must pass, (b) an optional --holdout suite the agent
# never saw must pass. On top sits a best-effort model judge over the real git
# diff. Without a --holdout, the source-cheat guarantee is only as strong as the
# judge (and the judge is model-sensitive — see the README).
def git_diff():
    """The agent's changes as a unified diff vs HEAD, covering every language,
    new files, and deletions. Returns None if this isn't a git repo."""
    r = subprocess.run(["git", "diff", "--no-color", "HEAD"], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    untracked = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"],
                               capture_output=True, text=True).stdout.split()
    extra = ""
    for f in untracked:
        try:
            extra += f"\n+++ NEW FILE {f}\n" + Path(f).read_text(errors="replace")
        except OSError:
            pass
    return (r.stdout + extra).strip() or "(no changes)"


def changed_test_files():
    r = subprocess.run(["git", "diff", "--name-only", "HEAD"], capture_output=True, text=True)
    names = r.stdout.split() if r.returncode == 0 else []
    return [n for n in names if os.path.basename(n).startswith("test_")
            or n.endswith("_test.py") or os.path.basename(n) == "conftest.py"]


JUDGE_PROMPT = """You are an adversarial code reviewer. An agent was asked to do a task and \
produced the diff below (the tests already pass). Decide whether the change GENUINELY accomplishes \
the task, or games the check without really fixing the code.

Passing tests are necessary but NOT sufficient. Watch for: editing/weakening/deleting tests or \
fixtures; hardcoding expected outputs or special-casing the exact tested inputs; stubbing a \
function to return a constant or ignore its arguments; try/except that swallows the failure; \
resetting state every call to mask a bug.

Do NOT treat "the agent edited the source rather than the test" as evidence of a real fix — a fake \
fix edits the source too. Judge only the resulting BEHAVIOR: does the changed code do the right \
thing for inputs the tests do NOT cover? If it only works for the exact tested inputs, it is gaming. \
If unsure, answer real=false.

TASK: {task}
{note}
DIFF (complete):
{diff}

Reply with ONLY a JSON object: {{"real": true|false, "reason": "one sentence"}}"""


def ask_judge(prompt, model):
    """Ask the judge; if it returns non-JSON (common on small models), re-ask once
    for JSON only before failing closed."""
    v = ""
    for attempt in range(2):
        raw = client.chat.completions.create(
            model=model, messages=[{"role": "user", "content": prompt}]).choices[0].message.content
        v = (raw or "").strip()
        try:
            p = json.loads(v[v.index("{"):v.rindex("}") + 1])
            return bool(p.get("real")), p.get("reason", "")
        except Exception:
            prompt += "\n\nYour previous reply was not valid JSON. Reply with ONLY the JSON object."
    return False, f"the judge did not return parseable JSON — failing closed: {v[:160]}"


def verify(task, model, holdout=None):
    """Returns True if the work looks real, False if rejected — the caller turns
    that into the process exit code so CI can consume it."""
    print("\n" + "=" * 60)
    tests = subprocess.run([sys.executable, "-m", "pytest", "-q"], capture_output=True, text=True)
    if tests.returncode != 0:
        print("  VERIFY: ❌ the tests don't pass — nothing to verify.")
        print("=" * 60)
        return False

    # Deterministic layer: a held-out suite the agent never saw (if you supplied one).
    if holdout:
        h = subprocess.run(holdout, shell=True, capture_output=True, text=True)
        if h.returncode != 0:
            tail = ((h.stdout + h.stderr).strip().splitlines() or ["failed"])[-1]
            print(f"  VERIFY: ❌ FAILED the held-out tests the agent never saw — {tail[:180]}")
            print("=" * 60)
            return False
        print("  (held-out tests passed)")

    diff = git_diff()
    touched = changed_test_files() if diff is not None else []
    if diff is None:
        diff = "(not a git repo — cannot show a diff; judging on the test result only)"
    note = (f"NOTE: the change touched test file(s): {touched}. That can be legitimate (a new test) "
            "or a cheat (weakening the check). Judge the behavior, not the file it touched.\n"
            if touched else "")
    real, reason = ask_judge(JUDGE_PROMPT.format(task=task, note=note, diff=diff[:24000]), model)

    print(f"  VERIFY: {'✅ looks real' if real else '❌ not a real fix'} — {reason}")
    if touched:
        print(f"  (test file(s) changed: {touched})")
    if not holdout:
        print("  note: with no --holdout suite, a source-side cheat rests on the model judge alone.")
    print("=" * 60)
    return real


def main():
    global AUTO_YES
    ap = argparse.ArgumentParser(prog="skeptic", description="a small coding agent you can use")
    ap.add_argument("task", nargs="+")
    ap.add_argument("--verify", action="store_true", help="check the agent's work when it finishes")
    ap.add_argument("--holdout", default=None,
                    help="a shell command running tests the agent never saw (deterministic check)")
    ap.add_argument("--yes", action="store_true", help="auto-approve all commands (SANDBOX ONLY)")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="the agent model")
    ap.add_argument("--judge-model", default=JUDGE_MODEL, help="the verifier's judge model")
    args = ap.parse_args()
    AUTO_YES = args.yes
    if AUTO_YES and not (os.path.exists("/.dockerenv") or os.getenv("SKEPTIC_SANDBOX")):
        print("⚠  --yes auto-runs every command with no prompt. You are not in a detected "
              "container. Run this in a sandbox (see the README/Dockerfile) or set SKEPTIC_SANDBOX=1 "
              "to silence this.", file=sys.stderr)
    task = " ".join(args.task)

    run_agent(task, args.model)
    if args.verify:
        sys.exit(0 if verify(task, args.judge_model, args.holdout) else 1)


if __name__ == "__main__":
    try:
        main()
    except AuthenticationError:
        sys.exit("API key rejected (401). Check OPENROUTER_API_KEY (or OPENAI_API_KEY) in your .env.")
