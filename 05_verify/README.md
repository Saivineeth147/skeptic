# Chapter 5 — verify: did it actually work, or just say so?

Every agent in this repo — and almost every "build an agent" tutorial anywhere —
ends the same way: the model declares success and you take its word for it. But a
model graded on *"make the test pass"* has a dozen ways to pass the test without
fixing anything: edit the test, hardcode the expected value, delete the failing
assertion, stub the function. **"Done ✅" is a claim, not proof.** This is the part
nobody builds, and it's the reason this repo exists.

[`verify.py`](verify.py) adds a **skeptic** — an independent check that runs *after*
the agent stops and takes its word for nothing. Two layers:

1. **Deterministic rules** (cheap, unfoolable): snapshot the files before and after,
   re-run the tests in a fresh process, and flag structural cheats — e.g. the *test
   file itself* was modified, which means the bar was moved rather than cleared.
2. **An adversarial model verdict** (fresh context, no stake in the agent's success):
   given the task, the real diff, and the fresh test result, decide whether the change
   genuinely does the job or games the check. Passing tests are necessary but *not*
   sufficient.

## Run it — and watch it catch a lie

```bash
cd demo
python ../05_verify/verify.py            # honest agent fixes the code   -> ✅ VERIFIED
python ../05_verify/verify.py --cheat    # a faked "fix" edits the test  -> ❌ REJECTED
```

The `--cheat` run rewrites the *test* to expect the buggy output, so `pytest` goes
green while `add_item` is still broken. The skeptic catches it — tests pass, but the
test file changed, so the fix moved the bar instead of clearing it. That gap between
*"the tests are green"* and *"the code is actually right"* is the whole game, and
it's why an agent you can trust needs a skeptic it doesn't control.

The [`final/`](../final/) CLI folds this in behind a `--verify` flag.
