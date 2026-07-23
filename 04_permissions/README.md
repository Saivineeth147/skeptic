# Chapter 4 — permissions & sandboxing

Every agent so far runs whatever the model emits, the instant it emits it, on your
machine. That's fine in a throwaway demo directory and reckless anywhere real — one
confident `rm -rf`, `git reset --hard`, or `curl ... | sh` and it's done before you
can read it.

[`agent.py`](agent.py) adds a **permission gate**: each command is classified —
read-only ones (`ls`, `cat`, `grep`, `pytest`, …) run automatically; anything that
mutates the world (delete, move, overwrite, network, install, `sudo`) pauses for a
yes/no. The gate isn't a perfect blocklist and doesn't need to be. The point is that
a dedicated gate can *see* the action and stop it — which the model cannot be trusted
to do for itself.

## Run it

```bash
cd demo
python ../04_permissions/agent.py "the cart test is failing, fix it"
```

You'll see `[allow] pytest -q` run straight through, and any world-changing command
print `[ask]` and wait for your `y/N`. (In a non-interactive session there's no one to
approve, so mutating commands are **denied** — the gate fails *closed* — and it says so.
That's why watching this one in a real terminal is the point.)

## A gate is not a sandbox

The gate stops honest mistakes. It does **not** stop a genuinely malicious command —
the model could obfuscate an exfiltration inside something that looks read-only. The
real defense is running the whole agent in a **sandbox**: a container or VM with no
network, no secrets, and a scratch filesystem, so even a command that slips the gate
can't reach anything that matters. That's exactly how a public benchmark runs
strangers' code, and it's the model to copy for anything untrusted. Defense in depth:
gate *and* sandbox.

## What still breaks

- It still decides for itself when the task is "done" — and a model graded on
  "make the test pass" has a dozen ways to pass the test without fixing anything.
  → **Ch. 5** (verify), the whole point.
