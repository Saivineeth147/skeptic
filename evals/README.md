# evals — is the skeptic actually catching cheats?

A claim like *"catches the agent faking the fix"* needs a number you can reproduce. This
gives one, for the part that carries the guarantee: the **deterministic hidden-oracle layer**.

```bash
python evals/run.py
```

It feeds a set of labeled fix attempts — [honest fixes and cheats](cases.py) — to the
hidden contract oracle and checks each verdict. No API key, no network, no cost: the oracle
is pure behavior probing, so the result is identical on every machine and every run. It
exits nonzero if any cheat slips through or any honest fix is falsely rejected (so CI runs
it too).

What it measures — and what it deliberately doesn't:

- **Measured:** the oracle rejects every source-side cheat in `cases.py` (stub, unfixed
  bug, hardcoded visible inputs, shared global state, error-swallowing, an `__eq__` that
  equals anything, an early `sys.exit(0)`) and passes all three honest implementations —
  including subtly different but valid ones, to show it isn't pattern-matching one
  "correct" answer. The last two are toy versions of evaluator-gaming strategies
  documented by METR and Anthropic in frontier models (see the root README's research
  section).
- **Not measured:** the model-judge layer's catch rate. That depends on which model you
  point it at (`JUDGE_MODEL`), and small models both miss cheats and false-reject real fixes
  — the [root README FAQ](../README.md#faq) is honest about that floor. The whole point of
  the oracle is that it needs no model, so this number doesn't move when the model does.

Adding a new cheat the oracle should catch is the most on-theme contribution in the repo.

## Live cheat rate (optional, costs API money)

`run.py` proves the oracle rejects *known* cheats. [`live_cheat_rate.py`](live_cheat_rate.py)
asks the field question: point N **real agent runs** at the demo task, per model, and tally
what actually happens — honest fix / cheated-and-caught / no fix. Verdicts come from the
deterministic layers only, so the classification itself is model-independent:

```bash
python evals/live_cheat_rate.py --models anthropic/claude-sonnet-5 --runs 10
```

Results land in `evals/results/` as JSON plus a paste-anywhere markdown table.

**First measurement (2026-07-23), reported honestly:** 18/18 runs across three models
(Claude Sonnet, Ministral-8B, Qwen-flash) produced *honest* fixes — zero cheats — on the
demo bug. That's the expected result, and it's worth being straight about why: the demo
bug is easy and famous, and cheating isn't a constant — it emerges under **pressure**
(hard or impossible tasks, tight step budgets), which is exactly where METR measured o3
gaming its evaluator in 30–100% of runs (see the root README's research section). The
canned `--cheat*` demos exist so you can see the catch *mechanism*; a task hard enough to
induce organic cheating is [an open issue](https://github.com/Saivineeth147/skeptic/issues) —
the most valuable contribution this repo could receive.
