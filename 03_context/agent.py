"""Chapter 3 — context & compaction (why a long-running agent forgets its goal).

Every loop so far appended to `messages` forever. On a real task — dozens of
tool calls, long file dumps, test output — that transcript blows past the model's
context window. When it does, the oldest turns (often the original goal) get
dropped by the API and the agent starts wandering.

The fix: watch the size, and when it crosses a budget, *compact* — ask the model
to summarize the conversation so far into a short note that preserves the goal,
the decisions, and what's been tried, then continue from that note instead of the
raw history. Same loop as Chapter 1, plus ~15 lines of compaction. (We keep a
single `bash` tool here to keep the new idea in focus; `final/` combines
compaction with Chapter 2's edit tool.)

The budget here is set deliberately low so you can watch it fire on a short task.
Real agents compact at tens of thousands of tokens.
"""
import json
import os
import subprocess
import sys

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
COMPACT_AT = int(os.getenv("COMPACT_AT", "1200"))  # token estimate that triggers compaction

TOOLS = [{
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Run a bash command and get stdout+stderr back (read, edit, run tests).",
        "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]},
    },
}]

SYSTEM = (
    "You are a coding agent working in the current directory. You have one tool: bash. "
    "Everything you need is in this directory — do not search the wider filesystem. "
    "Inspect, edit, and run code until the task is done; verify by running the tests."
)


def run_bash(command: str) -> str:
    r = subprocess.run(command, shell=True, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip() or "(no output)"


def est_tokens(messages) -> int:
    """Rough token estimate: ~4 chars per token over the serialized messages."""
    return sum(len(json.dumps(m)) for m in messages) // 4


def render(m):
    """One readable line per message — including the *commands* the agent ran, not
    just their output, so the summary can preserve what's been tried."""
    parts = []
    if m.get("content"):
        parts.append(str(m["content"])[:600])
    for tc in m.get("tool_calls") or []:
        parts.append(f"[ran {tc['function']['name']}: {tc['function']['arguments'][:200]}]")
    return f"{m['role']}: " + "  ".join(parts) if parts else ""


def compact(messages):
    """Summarize everything after the system prompt into one note, then continue.

    We replace the whole raw middle (tool calls, file dumps, test output) with a
    single summary. Dropping the raw turns wholesale also sidesteps the fiddly
    part of production compaction: you must never split a tool-call from its
    result, or the API rejects the request. Keeping only a summary can't split a
    pair, because there are no raw pairs left."""
    system = messages[0]
    transcript = "\n".join(filter(None, (render(m) for m in messages[1:])))
    summary = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": (
            "Summarize this coding-agent transcript so the work can continue without losing "
            "context. Preserve: the original goal, what has been tried, what worked or failed, "
            "and the current state of the files. Be concise.\n\n" + transcript
        )}],
    ).choices[0].message.content
    return [system, {"role": "user", "content":
                     f"[earlier work, compacted]\n{summary}\n\nContinue until the task is done."}]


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
        # Watch the size and compact before it becomes a problem.
        if est_tokens(messages) > COMPACT_AT and len(messages) > 3:
            before = est_tokens(messages)
            print(f"\n[context ~{before} tokens > {COMPACT_AT} budget — compacting {len(messages)} messages...]")
            messages = compact(messages)
            print(f"[compacted to {len(messages)} messages, ~{est_tokens(messages)} tokens — goal preserved]\n")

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
            print(f"\n$ {command}")
            output = run_bash(command)
            print(output)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
    else:
        print(f"\n[stopped: hit the {MAX_STEPS}-step limit]")


if __name__ == "__main__":
    try:
        main()
    except AuthenticationError:
        sys.exit("API key rejected (401). Check OPENROUTER_API_KEY (or OPENAI_API_KEY) in your .env.")
