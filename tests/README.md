# tests

A repo whose whole point is *not trusting "it works" on faith* had better test itself.

```bash
pip install -r requirements.txt
pytest tests/ -q
```

**No API key, no network, no cost.** The judge is mocked; the deterministic layers run
for real. What's covered:

- `test_classifier.py` — the permission gate auto-allows read-only commands and stops
  mutating ones, including the pipe/chain/flag bypasses (`echo x | tee f`, `cat f | xargs rm`,
  `find . -delete`, `git branch -D`) a first-word-only classifier let through. Both the
  Chapter 4 and `final/` classifiers are held to the same table.
- `test_oracle.py` — the hidden contract oracle passes honest fixes (including a valid
  *alternative* implementation) and rejects source-side cheats, with no model in the loop.
- `test_judge.py` — the judge parses clean JSON, recovers a verdict from prose, retries
  once on garbage, and **fails closed** when it never returns JSON.
- `test_units.py` — the small helpers (test-file detection, diff rendering).

For a reproducible cheat-catch *rate* rather than pass/fail, see [`../evals/`](../evals/).
