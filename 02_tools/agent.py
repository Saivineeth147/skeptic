"""Chapter 2 — why not just give it bash forever?

Chapter 1's agent did everything through one `bash` tool. That works, but your
harness only ever sees an opaque command string. It can't render a clean diff,
it can't tell a safe read from a destructive write, and it can't enforce any
invariant about *how* an edit happens. The moment you want to gate, show, or
verify an action, you promote it from bash to a dedicated tool with typed
arguments your code can actually reason about.

Here we add read_file and edit_file — and edit_file enforces something bash
never could: it refuses to write if the file changed since the agent last read
it (a stale-edit guard), and refuses an ambiguous replacement. Same loop as
Chapter 1; the leverage is entirely in the richer tools.
"""
import json
import os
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
MODEL = os.getenv("AGENT_MODEL", "anthropic/claude-sonnet-5")
MAX_STEPS = int(os.getenv("MAX_STEPS", "40"))

TOOLS = [
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Read a text file and return its contents. Read a file before you edit it.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    }},
    {"type": "function", "function": {
        "name": "edit_file",
        "description": (
            "Replace exactly one occurrence of `old` with `new` in a file. You must read the "
            "file first. Fails if the file changed since you read it, if `old` is not found, or "
            "if `old` appears more than once — add surrounding lines to make `old` unique."
        ),
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"},
            "old": {"type": "string", "description": "Exact text to replace (unique in the file)."},
            "new": {"type": "string", "description": "Text to replace it with."},
        }, "required": ["path", "old", "new"]},
    }},
    {"type": "function", "function": {
        "name": "bash",
        "description": "Run a bash command (use it to run tests and code, not to edit files).",
        "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]},
    }},
]

# The harness owns state the model can't see. Here: what each file looked like the
# last time the agent read it. That single fact lets edit_file guarantee an
# invariant — "don't clobber a file that changed under you" — that a bash `sed`
# can never enforce, because bash hands us only a string.
_last_read: dict[str, str] = {}


def read_file(path: str) -> str:
    try:
        content = Path(path).read_text()
    except OSError as e:
        return f"error: {e}"
    _last_read[os.path.abspath(path)] = content  # key on the absolute path
    return content


def edit_file(path: str, old: str, new: str) -> str:
    key = os.path.abspath(path)
    if key not in _last_read:
        return "error: read the file first so I can check it hasn't changed."
    try:
        current = Path(path).read_text()
    except OSError as e:
        return f"error: {e}"
    if current != _last_read[key]:
        _last_read.pop(key, None)
        return "error: file changed since you read it. Read it again, then edit."
    if old not in current:
        return "error: `old` text not found in the file."
    if current.count(old) > 1:
        return "error: `old` appears more than once — add surrounding lines to make it unique."
    updated = current.replace(old, new, 1)
    Path(path).write_text(updated)
    _last_read[key] = updated
    return "ok: edited."


def bash(command: str) -> str:
    r = subprocess.run(command, shell=True, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip() or "(no output)"


HANDLERS = {"read_file": read_file, "edit_file": edit_file, "bash": bash}

SYSTEM = (
    "You are a coding agent working in the current directory — do not search the wider "
    "filesystem. Read files before editing them. Make small, precise edits with edit_file, "
    "then run the tests with bash to verify. Never claim a fix works without running it."
)


def assistant_turn(msg):
    turn = {"role": "assistant", "content": msg.content or ""}
    if msg.tool_calls:
        turn["tool_calls"] = [
            {"id": c.id, "type": "function",
             "function": {"name": c.function.name, "arguments": c.function.arguments}}
            for c in msg.tool_calls
        ]
    return turn


def dispatch(call) -> str:
    """Parse the tool call and run the handler, turning any failure into a message
    the model can read and recover from (never a crash)."""
    try:
        args = json.loads(call.function.arguments)
        handler = HANDLERS[call.function.name]  # KeyError if the model invents a tool
        return handler(**args)                  # TypeError on wrong/missing args
    except Exception as e:
        return f"error: {call.function.name} failed ({e})"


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
            print(f"\n[{call.function.name}] {call.function.arguments}")
            output = dispatch(call)
            print(output)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
    else:
        print(f"\n[stopped: hit the {MAX_STEPS}-step limit]")


if __name__ == "__main__":
    try:
        main()
    except AuthenticationError:
        sys.exit("API key rejected (401). Check OPENROUTER_API_KEY (or OPENAI_API_KEY) in your .env.")
