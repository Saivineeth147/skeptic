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
  bug, hardcoded visible inputs, shared global state, error-swallowing) and passes all
  three honest implementations — including subtly different but valid ones, to show it isn't
  pattern-matching one "correct" answer.
- **Not measured:** the model-judge layer's catch rate. That depends on which model you
  point it at (`JUDGE_MODEL`), and small models both miss cheats and false-reject real fixes
  — the [root README FAQ](../README.md#faq) is honest about that floor. The whole point of
  the oracle is that it needs no model, so this number doesn't move when the model does.

Adding a new cheat the oracle should catch is the most on-theme contribution in the repo.
