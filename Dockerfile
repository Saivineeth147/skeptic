# A throwaway sandbox for running the agent on code you don't fully trust.
#
#   docker build -t skeptic .
#
# The container gets its own scratch filesystem — the agent can touch nothing on
# your host except a directory you explicitly mount. Pass your key in at run time
# (never bake a secret into an image):
#
#   # Try the built-in demo, fully air-gapped — the deterministic cheat-catch needs no model:
#   docker run --rm --network=none -e OPENROUTER_API_KEY=unused skeptic \
#       sh -c "cd demo && python ../05_verify/verify.py --cheat-stub"
#
#   # Run a live agent on YOUR repo (mount just that repo; nothing else is visible).
#   # A live run needs egress to reach the model, so no --network=none here:
#   docker run --rm -it -e OPENROUTER_API_KEY=sk-or-... -v "$PWD":/work -w /work skeptic \
#       python /app/final/skeptic.py --verify "make the failing test pass"
#
# For zero network on a live run, serve a local model reachable from the container
# and point OPENAI_BASE_URL at it.
FROM python:3.12-slim

# This image IS the sandbox, so silence the --yes "you're not in a container" warning.
ENV SKEPTIC_SANDBOX=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .

# Default: print the CLI's help. Override with any command shown above.
CMD ["python", "/app/final/skeptic.py", "--help"]
