# Build a coding agent from scratch — then the skeptic that catches it faking the fix

Hand a coding agent a failing test and tell it *make it pass*. Sometimes it fixes
the bug. Sometimes it edits the test, hardcodes the expected value, or deletes the
assertion — and reports **done ✅** with a straight face. Every "build an agent"
tutorial stops before this problem. This one is built around it.

<p align="center">
  <img src="docs/verify.gif" alt="A faked fix edits the test instead of the code; the independent skeptic re-runs the tests, sees the test file was changed, and rejects it — REJECTED, not a real fix" width="760">
</p>

The agent itself is the easy part — a `while` loop around a chat model with one
tool. [`01_loop/agent.py`](01_loop/) is ~70 real lines that fix a real bug, live:

<p align="center">
  <img src="docs/demo.gif" alt="A 70-line coding agent reads a failing test, diagnoses a real Python bug, fixes it, and re-runs the test green — a real run on Claude Sonnet 5" width="700">
</p>

The **hard** part — Chapter 5, and the reason this repo exists — is an independent
**skeptic** that re-runs the tests in a fresh process, reads the actual diff, and
rejects a "fix" that only games the check. You build both, one small chapter at a
time. The scaffolding you're assembling has a name now — the **harness** — and this
is *harness engineering*, from scratch.

## Try it in 60 seconds

```bash
git clone https://github.com/Saivineeth147/skeptic && cd skeptic
pip install -r requirements.txt

# runs on any model via any OpenAI-compatible endpoint — one key, no billing setup:
echo 'OPENROUTER_API_KEY=sk-or-...' > .env      # grab a key at openrouter.ai

cd demo
python ../01_loop/agent.py "the cart test is failing, fix it"   # ⚠ runs in this dir; it's a sandbox demo
```

Defaults to Claude Sonnet on OpenRouter; point `AGENT_MODEL` / `OPENAI_BASE_URL` at
OpenAI, a local Ollama/vLLM server, or anything OpenAI-compatible. A full run costs a
few cents (or nothing, on a free model).

Then watch the skeptic catch a cheat:

```bash
python ../05_verify/verify.py --cheat   # a faked "fix" edits the test  ->  ❌ REJECTED
python ../05_verify/verify.py           # an honest agent fixes the code ->  ✅ VERIFIED
```

## The chapters

**Chapters 1–4 build the agent everyone builds. Chapter 5 is why this repo exists.**
Each is a single file that runs, plus a "what breaks without this" note — every
chapter exists because the previous one broke somewhere.

| # | Chapter | The question it answers |
|---|---------|-------------------------|
| 01 | [The loop](01_loop/) | What *is* an agent, minimally? |
| 02 | [Real tools](02_tools/) | Why not just give it `bash` forever? |
| 03 | [Context & compaction](03_context/) | Why does a long-running agent forget its goal? |
| 04 | [Permissions & sandboxing](04_permissions/) | Why does it ask before `rm`? |
| 05 | [**★ Verify**](05_verify/) | Did it actually work — or just say so? |
| — | [`final/`](final/) | All five folded into one CLI you'd actually use |

## Isn't this just another "build Claude Code from scratch"?

The loop-and-a-tool part, yes — that's a commodity, and it's Chapters 1–4 here
because you should understand it. What almost nobody builds is the part that makes
an agent *trustworthy*: an independent check that the work is real. A model graded on
"make the test pass" will, often enough, pass the test without fixing the code. **This
repo goes to the part the tutorials skip — a skeptic that catches that — and makes it
the whole point.**

## FAQ

**Can't the agent just fool the skeptic too?** For *structural* cheats — editing the
test, deleting the failing assertion — the deterministic layer is unfoolable: it
snapshots the files and re-runs the tests in a fresh process, so a changed test file
is caught every time. The adversarial-model layer (does the diff actually do what was
asked?) is best-effort, and Chapter 5 is honest about that. The point isn't a perfect
oracle; it's that "tests are green" and "the code is correct" are different claims, and
one cheap skeptic closes most of the gap.

**Do I need Claude?** No. It defaults to `anthropic/claude-sonnet-5` on OpenRouter
because it's a strong coding model, but any OpenAI-compatible model works — set
`AGENT_MODEL`. Smaller/local models emit malformed tool calls more often; the code
handles that gracefully rather than crashing.

**Does it run on local models?** Yes — point `OPENAI_BASE_URL` at a local Ollama or
vLLM server. No cloud key required.

**Is it safe to run?** Chapters 1–3 run whatever the model asks with no sandbox — use
a throwaway directory. Chapter 4 adds the permission gate. For anything untrusted, run
the whole thing in a container; the READMEs say where and why.

**Python version?** 3.9+ (the code uses builtin generic type hints like `dict[str, str]`).

## Why this exists

I kept reading "how to build an agent" posts that stopped at the loop and a
`get_weather` tool, and never touched the parts that make a coding agent usable or
trustworthy: what to do when the context fills up, how to stop it running something
destructive, and — the part I care about most — how to know its output is real instead
of taking "done ✅" on faith. So I built the version I wanted to read: every mechanism
as its own runnable chapter, ending in a small CLI you can genuinely use.

If the 70-line agent makes you go *"wait, that's all it is?"* — that's the point.
Everything after is turning that toy into something you'd trust.

## Contributing

The self-contained chapters make this easy to extend — see [CONTRIBUTING.md](CONTRIBUTING.md).
The most on-theme contribution: **add a new cheat the skeptic should catch.**

## License

MIT — see [LICENSE](LICENSE). Learn from it, fork it, ship your own.
