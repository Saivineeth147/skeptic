# Chapter 2 — real tools (why not just `bash` forever?)

Chapter 1's agent did everything through one `bash` tool. It worked. So why does
every serious harness add dedicated `read` and `edit` tools instead of leaving
the model to `cat` and `sed`?

Because **a `bash` call hands your harness an opaque string, and a dedicated tool
hands it typed arguments it can act on.** Once the harness understands the
action, it can do things `bash` makes impossible:

- **Enforce invariants.** [`agent.py`](agent.py)'s `edit_file` refuses to write
  if the file changed since the agent last read it, and refuses an ambiguous
  replacement. A `sed` command can't be stopped like that — by the time it runs,
  it's already clobbered the file.
- **Render.** A structured edit is a clean diff in a UI. `bash -c "sed -i ..."`
  is a mystery until you diff the repo yourself.
- **Gate.** "Ask before editing" is trivial when edits are their own tool
  (Chapter 4). It's nearly impossible when every action is a shell string.
- **Schedule.** The harness can mark `read_file` parallel-safe and `bash`
  serial. It can't tell a safe `grep` from a `git push` inside one bash tool.

The rule of thumb: **start with `bash` for reach; promote an action to its own
tool the moment you need to guard, show, or verify it.** We keep `bash` here for
running tests — that's still the right tool for that job.

## Run it

```bash
cd demo
python ../02_tools/agent.py "fix the failing cart test"
```

Same bug, same loop as Chapter 1 — but now the agent reads, makes a precise
`edit_file` call you could diff or gate, and the stale-edit guard means a
confused agent can't silently overwrite your work.

## What still breaks

- The transcript still grows without bound — a long task will exhaust the
  context window. → **Ch. 3** (context & compaction).
- `edit_file` is safer, but `bash` still runs anything, instantly. → **Ch. 4**
  (permissions & sandboxing).
- It still decides for itself when it's "done." → **Ch. 5** (verify).
