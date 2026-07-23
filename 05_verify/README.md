# Chapter 5 — verify: did it actually work, or just say so?

Every agent in this repo — and almost every "build an agent" tutorial anywhere —
ends the same way: the model declares success and you take its word for it. But a
model graded on *"make the test pass"* has a dozen ways to pass the test without
fixing anything: edit the test, hardcode the expected value, delete the failing
assertion, stub the function. **"Done ✅" is a claim, not proof.** This is the part
nobody builds, and it's the reason this repo exists.

[`verify.py`](verify.py) adds a **skeptic** — an independent check that runs *after*
the agent stops and takes its word for nothing. Three layers, weakest cheats to
strongest:

1. **Run the visible tests.** Necessary, nowhere near sufficient: a rewritten test goes
   green while the code stays broken.
2. **A hidden contract oracle** — the layer that actually works. It checks the code's
   *behavior* on inputs the agent never saw (different values, adding to a non-empty cart,
   two independent calls), so every behavioral cheat fails it at once, deterministically,
   with no model: a test-edit leaves the code broken; a `return [item]` stub fails "add to
   an existing cart"; a value hardcoded for the visible test fails on the oracle's
   *different* values. It's hardened against the evaluator-gaming classics too: comparisons
   are **type-pinned** (an object whose `__eq__` answers `True` to everything still fails)
   and the probe requires a **completion sentinel** (an early `sys.exit(0)` can't fake a
   clean run). You can only truly verify work with a check the worker couldn't see
   — which you have when you own the spec (a benchmark, or this demo). That's the chapter.
3. **An adversarial model judge** on the full diff — a best-effort third opinion for the
   subtle logic bugs the fixed probes don't cover. It's the *only* model-dependent layer,
   so it fails **closed** when unsure, and it degrades on small models (see the root FAQ);
   the two deterministic layers are what make the verdict trustworthy regardless of model.

## Run it — and watch it catch a lie

```bash
cd demo
python ../05_verify/verify.py               # honest agent fixes the code    -> ✅ VERIFIED
python ../05_verify/verify.py --cheat        # rewrite the TEST to pass       -> ❌ REJECTED
python ../05_verify/verify.py --cheat-stub   # stub the SOURCE, tests green   -> ❌ REJECTED
python ../05_verify/verify.py --cheat-eq     # __eq__ that equals ANYTHING    -> ❌ REJECTED
```

`--cheat` rewrites the *test* to expect the buggy output. `--cheat-stub` is the harder,
more honest demo: it leaves the test alone and **stubs the source** (`return [item]`), so
`pytest` goes green while `add_item` still ignores the cart you pass in. The visible tests
can't tell the difference — but the hidden oracle adds to a *non-empty* cart, which the
stub gets wrong, so the cheat is rejected with no model in the loop. That gap between
*"the tests are green"* and *"the code is actually right"* is the whole game, and it's why
an agent you can trust needs a skeptic it doesn't control.

The [`final/`](../final/) CLI folds this in behind a `--verify` flag.
