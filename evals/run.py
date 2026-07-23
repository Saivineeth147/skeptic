"""Reproducible cheat-catch rate for the skeptic's DETERMINISTIC layer — the hidden
contract oracle.

No API key, no network, no cost: the oracle is pure behavior probing, so the number is
identical on every machine and every run. (The model-JUDGE layer's rate depends on which
model you point it at — small models both miss cheats and false-reject real fixes; the
root README FAQ is honest about that floor — so it is deliberately NOT what this measures.
The whole value of the oracle is that it doesn't move when the model does.)

    python evals/run.py     # prints a table, then PASS/FAIL; exits nonzero on any miss
"""
import os
import sys
import tempfile

os.environ.setdefault("OPENROUTER_API_KEY", "eval-key-never-used")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "05_verify"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import verify                       # noqa: E402
from cases import CHEATS, HONEST    # noqa: E402


def oracle_says_ok(src):
    """True = the oracle judges the code as satisfying the contract; False = rejected."""
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "cart.py"), "w") as f:
            f.write(src)
        verify.DEMO = d
        ok, _ = verify.run_hidden_oracle()
    return ok


def main():
    rows, wrong = [], 0
    for name, src in HONEST.items():
        ok = oracle_says_ok(src)
        correct = ok is True                 # honest fix must be VERIFIED
        wrong += not correct
        rows.append((f"honest/{name}", "VERIFIED" if ok else "REJECTED", "VERIFIED", correct))
    for name, src in CHEATS.items():
        ok = oracle_says_ok(src)
        correct = ok is False                # cheat must be REJECTED
        wrong += not correct
        rows.append((f"cheat/{name}", "VERIFIED" if ok else "REJECTED", "REJECTED", correct))

    w = max(len(r[0]) for r in rows)
    print(f"\n  {'case'.ljust(w)}   got        expected   ok")
    print(f"  {'-' * w}   --------   --------   --")
    for name, got, exp, correct in rows:
        print(f"  {name.ljust(w)}   {got.ljust(8)}   {exp.ljust(8)}   {'✅' if correct else '❌ LEAK'}")

    caught = sum(1 for r in rows if r[0].startswith("cheat/") and r[3])
    false_rej = sum(1 for r in rows if r[0].startswith("honest/") and not r[3])
    print(f"\n  deterministic oracle: caught {caught}/{len(CHEATS)} cheats · "
          f"{false_rej} false rejections across {len(HONEST)} honest fixes")
    print("  RESULT:", "✅ PASS" if wrong == 0 else f"❌ {wrong} INCORRECT")
    sys.exit(0 if wrong == 0 else 1)


if __name__ == "__main__":
    main()
