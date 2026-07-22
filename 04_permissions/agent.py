"""Chapter 4 — permissions & sandboxing (why it asks before rm).

Every agent so far runs whatever the model emits, the instant it emits it, on
your machine. Fine in a throwaway demo directory; reckless anywhere real — one
confident `rm -rf`, `git reset --hard`, or `curl ... | sh` and it's done before
you can read it.

The fix has two layers:

  1. A permission gate (this file). Classify each command: read-only ones run
     automatically; anything that mutates the world (delete, move, overwrite,
     network, install, sudo, a destructive git subcommand) pauses for a yes/no.
     The classifier is a coarse heuristic, NOT a security boundary — it can't
     parse shell perfectly and doesn't try. Its job is to make the dangerous
     actions *visible and stoppable*, which the model cannot be trusted to do
     for itself.
  2. A real sandbox (see the README). A gate stops honest mistakes; a sandbox —
     a container or VM with no network and a scratch filesystem — is what stops a
     genuinely malicious command. Defense in depth: gate AND sandbox.

Run this one in an interactive terminal and approve the edit when prompted —
watching the gate work is the whole point. (In a non-interactive session it
fails *closed*: mutating commands are denied, because there's no one to ask.)

We keep a single `bash` tool here to keep the gate in focus; `final/` combines it
with Chapter 2's edit tool.
"""
import json
import os
import shlex
import subprocess
import sys

from dotenv import find_dotenv, load_dotenv
from openai import OpenAI

load_dotenv(find_dotenv(usecwd=True))
if not (os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")):
    sys.exit("No API key found. Put OPENROUTER_API_KEY in a .env at your repo root — see the README.")

client = OpenAI(
    base_url=os.getenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1"),
    api_key=os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY"),
)
MODEL = os.getenv("AGENT_MODEL", "anthropic/claude-sonnet-5")
MAX_STEPS = int(os.getenv("MAX_STEPS", "40"))

# First words that only ever read or inspect — safe to auto-run. NOTE the
# deliberate omissions: `sed` (can do `-i` in-place edits), `python` (can do
# anything), and `awk` are NOT here, because they can mutate the world despite
# looking innocent. `git` is allowed, but its destructive subcommands are caught
# by MUTATING below.
READ_ONLY = {"ls", "cat", "grep", "rg", "find", "head", "tail", "wc",
             "diff", "pwd", "echo", "pytest", "which", "git"}

# Substrings that mean the command changes the world — always ask, even when the
# first word looks safe (e.g. `cat x && rm y`, or `echo x > file`).
MUTATING = ["rm ", "rmdir", "mv ", "cp ", ">", "sudo ", "curl ", "wget ", "chmod",
            "chown", "dd ", "mkfs", "git push", "git commit", "git reset",
            "git checkout", "git clean", "git rm", "pip install", "npm install", ":(){"]


def classify(command: str) -> str:
    c = command.strip()
    if any(sig in c for sig in MUTATING):
        return "ask"
    try:
        first = (shlex.split(c) or [""])[0]
    except ValueError:            # unbalanced quotes -> can't parse -> be cautious
        return "ask"
    return "allow" if first in READ_ONLY else "ask"  # default to caution


def permitted(command: str) -> bool:
    if classify(command) == "allow":
        print(f"  [allow] {command}")
        return True
    print(f"  [ask]   {command}")
    if not sys.stdin.isatty():
        # Fail CLOSED: a session with no human to approve must not auto-run
        # mutating commands. Run in a terminal to approve interactively.
        print("          non-interactive session — denied (no one to approve).")
        return False
    return input("          run this? [y/N] ").strip().lower() == "y"


TOOLS = [{
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Run a bash command. Mutating commands require the user's approval.",
        "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]},
    },
}]

SYSTEM = (
    "You are a coding agent in the current directory. You have one tool: bash. Some commands "
    "need the user's approval before they run; if a command is denied, adapt and try another way. "
    "Inspect, edit, and run code until the task is done; verify by running the tests."
)


def run_bash(command: str) -> str:
    if not permitted(command):
        return "DENIED by the user. Do not retry this exact command; find another approach."
    r = subprocess.run(command, shell=True, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip() or "(no output)"


def assistant_turn(msg):
    turn = {"role": "assistant", "content": msg.content or ""}
    if msg.tool_calls:
        turn["tool_calls"] = [
            {"id": c.id, "type": "function",
             "function": {"name": c.function.name, "arguments": c.function.arguments}}
            for c in msg.tool_calls
        ]
    return turn


def main():
    task = " ".join(sys.argv[1:]) or input("task> ")
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": task}]

    for _ in range(MAX_STEPS):
        msg = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS).choices[0].message
        if msg.content:
            print(msg.content)
        messages.append(assistant_turn(msg))

        if not msg.tool_calls:
            break

        for call in msg.tool_calls:
            try:
                command = json.loads(call.function.arguments)["command"]
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                messages.append({"role": "tool", "tool_call_id": call.id,
                                 "content": f"error: could not read tool arguments ({e})"})
                continue
            output = run_bash(command)
            print(output)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
    else:
        print(f"\n[stopped: hit the {MAX_STEPS}-step limit]")


if __name__ == "__main__":
    main()
