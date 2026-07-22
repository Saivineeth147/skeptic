# Chapter 3 — context & compaction

Chapters 1 and 2 appended to `messages` forever. That's fine for a three-step
fix and fatal for a real task: an hour of tool calls, file dumps, and test output
blows past the model's context window. When it does, the API drops the *oldest*
turns first — which is usually the original goal — and the agent starts confidently
solving a problem you never asked about.

[`agent.py`](agent.py) adds ~15 lines that fix it: watch the running size, and when
it crosses a budget, **compact** — ask the model to summarize the work so far into a
short note that keeps the goal, the decisions, and what's been tried, then continue
from the note instead of the raw history.

## Run it (watch compaction fire)

The budget is set deliberately low so it triggers on a short task:

```bash
cd demo
COMPACT_AT=800 python ../03_context/agent.py "the cart test is failing, fix it"
```

You'll see `[context ~900 tokens > 800 budget — compacting 8 messages...]` mid-run,
then the agent carry on and finish. Real agents set the budget in the tens of
thousands of tokens; the mechanism is identical.

## The one subtlety

Production compaction usually keeps the last few turns *verbatim* for continuity —
but you can't split a tool call from its result or the API rejects the request, so
"keep the last N messages" has to respect those pairs. We sidestep it here by
compacting the whole middle into a summary (no raw pairs survive, so none can be
split). The [`final/`](../final/) CLI uses the same approach.

## What still breaks

- It still runs anything, instantly. → **Ch. 4** (permissions & sandboxing).
- It still decides for itself when it's "done." → **Ch. 5** (verify).
