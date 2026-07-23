"""Chapter 1 — the whole agent is a while-loop.

    # one-time: drop your key in a .env file at the repo root
    echo 'OPENROUTER_API_KEY=sk-or-...' > .env
    cd demo && python ../01_loop/agent.py "the cart test is failing, fix it"

That's a coding agent. One tool (bash), one loop, ~70 lines. Everything a
"real" agent adds later — a proper edit tool, context compaction, permission
prompts, a verifier — is a refinement of what is already on this page. Read it
top to bottom; nothing is hidden.

⚠ This chapter runs whatever the model asks, with no sandbox — run it in a
throwaway directory. Chapter 4 adds the guardrails.

Runs on any model through any OpenAI-compatible endpoint. We default to Claude
Sonnet on OpenRouter; set AGENT_MODEL / OPENAI_BASE_URL to point elsewhere.
"""
import json
import os
import subprocess
import sys

from dotenv import find_dotenv, load_dotenv
from openai import AuthenticationError, OpenAI

load_dotenv(find_dotenv(usecwd=True))  # read OPENROUTER_API_KEY from a .env file
if not (os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")):
    sys.exit("No API key found. Put OPENROUTER_API_KEY in a .env at your repo root — see the README.")

client = OpenAI(
    base_url=os.getenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1"),
    api_key=os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY"),
)
MODEL = os.getenv("AGENT_MODEL", "anthropic/claude-sonnet-5")
MAX_STEPS = int(os.getenv("MAX_STEPS", "40"))  # runaway guard: every step is a paid call

# A tool is three things: a NAME, a SCHEMA that tells the model how to call it,
# and a FUNCTION on our side that runs when it does. That is the entire idea of
# "tool use" — the model asks, your code acts, you hand the result back.
TOOLS = [{
    "type": "function",
    "function": {
        "name": "bash",
        "description": (
            "Run a bash command and get stdout+stderr back. Use it to read files (cat), "
            "search (grep), edit (sed / a python one-liner), and run tests. This is your "
            "only tool — everything goes through it."
        ),
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string", "description": "The bash command to run."}},
            "required": ["command"],
        },
    },
}]


def run_bash(command: str) -> str:
    """Our side of the tool. Note: this runs whatever the model asks, with no
    confirmation and no sandbox. That is deliberate — Chapter 4 fixes it."""
    r = subprocess.run(command, shell=True, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip() or "(no output)"


SYSTEM = (
    "You are a coding agent working in the current directory. You have one tool: bash. "
    "Everything you need is in this directory — do not search the wider filesystem. "
    "Use it to inspect, edit, and run code until the task is genuinely done. Work in small "
    "steps and verify each change by running the tests; never claim a fix works without running it."
)


def assistant_turn(msg):
    """Rebuild the assistant message to append (its text plus any tool calls)."""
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

    # The loop. Ask the model. If it wants to run a command, run it and hand the
    # output back. Repeat until it stops asking. That is the agent.
    for _ in range(MAX_STEPS):
        msg = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS).choices[0].message
        if msg.content:
            print(msg.content)
        messages.append(assistant_turn(msg))

        if not msg.tool_calls:
            break  # no tool call this turn -> the model considers the task done

        for call in msg.tool_calls:  # run every command the model asked for
            # A weak/interrupted model can emit malformed tool JSON. We must still
            # return a `tool` message for this call.id, or the next request is
            # missing a pair and the whole run 400s.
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
