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

## Flags

| Flag | What it does |
|------|--------------|
| `--verify` | When the agent stops, run the Chapter-5 skeptic: re-run the tests fresh, check the diff, and reject fixes that game the check (e.g. edited tests). |
| `--yes` | Auto-approve every command — no permission prompts. Use only in a sandbox. |
| `--model NAME` | Any model on your endpoint (default `anthropic/claude-sonnet-5`). |

```bash
python .../skeptic.py --verify "fix the timezone bug in billing.py"
python .../skeptic.py --yes --model openai/gpt-4o "add a --json flag to the CLI"
```

## Configuration

Runs on any OpenAI-compatible endpoint. Put a key in a `.env` at your repo root:

```
OPENROUTER_API_KEY=sk-or-...
# optional:
# OPENAI_BASE_URL=https://openrouter.ai/api/v1   # or OpenAI, a local Ollama/vLLM, ...
# AGENT_MODEL=anthropic/claude-sonnet-5
# COMPACT_AT=60000                                 # context budget before compaction
```

## What this is not

It's a teaching tool that happens to be usable, not a replacement for Cursor or
Claude Code. It has no editor integration, no multi-file planning, no MCP. What it
*does* have is every moving part laid out in the open — so when your production agent
does something surprising, you know exactly which of these five mechanisms to look at.
