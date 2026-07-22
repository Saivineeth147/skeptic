# Contributing

This repo is built to be easy to extend: every chapter is a **single, self-contained
file** you can read top to bottom, with no shared framework to learn. That makes it a
great place to add an idea and have it land cleanly.

## Setup

```bash
pip install -r requirements.txt
echo 'OPENROUTER_API_KEY=sk-or-...' > .env      # or point OPENAI_BASE_URL at a local model
```

## Good first contributions

Ranked by how welcome they are:

1. **Add a new cheat the skeptic should catch.** This is the most on-theme
   contribution there is. Right now the skeptic catches a rewritten test file. Add a
   scenario — and the check for it — where the agent games the task another way:
   hardcoding the expected return value, deleting the failing assertion, `try/except:
   pass` around the bug, stubbing the function to return a constant. A PR that adds a
   cheat *and* the detection for it is the ideal contribution.
2. **Port a chapter to another language.** A faithful TypeScript or Go port of a
   chapter (same structure, same "nothing hidden" spirit) helps a whole other audience.
3. **Add a chapter.** Natural next topics, each as its own runnable file: retries &
   streaming, subagents (one agent spawning another), MCP (inheriting a tool server),
   tool search (many tools without bloating the prompt).
4. **Sharpen an existing chapter** — a clearer comment, a better "what breaks without
   this" bullet, a fix.

Not sure where to start? Open an issue describing the idea first.

## The bar

- **Self-contained.** A chapter is one file that runs on its own. Don't factor shared
  code into a library — duplication is fine here; readability wins.
- **Readable top to bottom.** Comments should teach *why*, not narrate *what*. If a
  reader can't follow the file in one sitting, it's too clever.
- **It runs.** Every chapter must actually execute against a real model. Include the
  exact command in the chapter's README.
- **Minimal.** Add the one new idea the chapter is about; resist bundling extras.

By contributing you agree your work is licensed under the repo's [MIT License](LICENSE).
