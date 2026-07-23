# `final/` — the small coding agent you can actually use

The five chapters, assembled into one tool: the loop (Ch 1) · real read/edit/bash
tools with a stale-edit guard (Ch 2) · context compaction (Ch 3) · a permission gate
on dangerous commands (Ch 4) · an optional independent verifier (Ch 5).

It's one file, [`skeptic.py`](skeptic.py) — no framework, still readable in a
sitting. Point it at any project:

```bash
cd path/to/your/repo
python /path/to/skeptic/final/skeptic.py "make the failing test pass"
```

Run it from a **clean git tree**, so the diff the verifier reads is only the agent's work.
It executes model-generated shell commands — for untrusted work, run it in the shipped
[Docker sandbox](../Dockerfile).

## Flags

| Flag | What it does |
|------|--------------|
| `--verify` | When the agent stops, run the Chapter-5 skeptic: the tests must pass, then an adversarial judge reads the real **git diff** and rejects fixes that game the check (edited tests, stubs, hardcoded outputs). **Exits non-zero when the work is rejected**, so CI can gate on it. |
| `--holdout "CMD"` | A shell command that runs tests the agent never saw. This is the *deterministic* layer for a real repo — it must pass before the judge is even consulted, so a source-side cheat is caught with no model in the loop. |
| `--yes` | Auto-approve every command *and* file edit — no prompts. Warns unless it detects a sandbox. Use only in a container. |
| `--model NAME` | The agent model (default `anthropic/claude-sonnet-5`). |
| `--judge-model NAME` | The verifier's judge — ideally a strong model, independent of the agent (or set `JUDGE_MODEL`). Small models make a poor judge; see the [root FAQ](../README.md#faq). |

```bash
python .../skeptic.py --verify "fix the timezone bug in billing.py"
python .../skeptic.py --verify --holdout "pytest holdout/" "make parse_duration handle weeks"
python .../skeptic.py --yes --model openai/gpt-4o "add a --json flag to the CLI"   # in a sandbox
```

## Configuration

Runs on any OpenAI-compatible endpoint. Put a key in a `.env` at your repo root:

```
OPENROUTER_API_KEY=sk-or-...
# optional:
# OPENAI_BASE_URL=https://openrouter.ai/api/v1   # or OpenAI, a local Ollama/vLLM, ...
# AGENT_MODEL=anthropic/claude-sonnet-5
# JUDGE_MODEL=anthropic/claude-sonnet-5           # the verifier's judge (keep it strong)
# COMPACT_AT=60000                                 # context budget before compaction
```

## What this is not

It's a teaching tool that happens to be usable, not a replacement for Cursor or
Claude Code. It has no editor integration, no multi-file planning, no MCP. What it
*does* have is every moving part laid out in the open — so when your production agent
does something surprising, you know exactly which of these five mechanisms to look at.
