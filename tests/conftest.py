"""Shared test setup.

These tests need NO API key and make NO network calls — the judge is mocked. We set
a dummy key only so importing the agent modules (each sanity-checks for one at import
time) doesn't sys.exit before a single test runs, and we put the two importable single
files (verify.py, skeptic.py) on the path.
"""
import os
import sys

os.environ.setdefault("OPENROUTER_API_KEY", "test-key-never-used")

ROOT = os.path.dirname(os.path.dirname(__file__))
for sub in ("05_verify", "final"):
    p = os.path.join(ROOT, sub)
    if p not in sys.path:
        sys.path.insert(0, p)
