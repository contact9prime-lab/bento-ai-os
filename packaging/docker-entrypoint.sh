#!/bin/sh
# What has to happen between `docker run` and a server somebody can reach.
#
# Exactly one thing, and it is a security decision rather than a setup step:
# AgentOS refuses to listen on anything but loopback until remote access is
# explicitly turned on with a passphrase. That refusal is right — the agent has a
# real shell, so an open port is an open shell — but in a container loopback means
# "reachable by nothing", because the port you publish is on the host's side of a
# network namespace the server cannot see.
#
# So a container MUST bind 0.0.0.0, which means it must have a passphrase. This
# script's whole job is to make that a stated requirement with a way to satisfy it,
# instead of a `serve` that exits 4 with a message about a Settings panel nobody
# can open yet.
set -e

# AGENTOS_PORT wins; otherwise the PORT a host hands every container (Render,
# Railway, Fly, Koyeb and Cloud Run all set one and route only to it); otherwise
# 8321. Without the middle step a one-click deploy listened on a port nobody sent
# traffic to, and the host marked it failed.
PORT="${AGENTOS_PORT:-${PORT:-8321}}"

# The environment's own Python, never `uv run`. Each `uv run` checks the lock and the
# environment before it starts anything (5 s for the first one, measured), and a container
# starts from a clean copy of the image every time, so it paid that on every start. An image
# built before the environment lived here falls back to uv.
PY=/opt/agentos/.venv/bin/python
if [ -x "$PY" ]; then
  bento() { "$PY" -m agentos "$@"; }
  py() { "$PY" "$@"; }
else
  PY=""
  bento() { uv run bento "$@"; }
  py() { uv run python "$@"; }
fi

say()  { printf '\033[36m▲ %s\033[0m\n' "$*"; }
die()  { printf '\033[31m✗ %s\033[0m\n' "$*" >&2; exit 1; }

# A file first: `docker inspect` shows every environment variable, so a passphrase
# passed as -e is readable by anyone who can talk to the daemon. The _FILE form is
# what docker/podman secrets mount, and it is the one to prefer.
if [ -n "${AGENTOS_PASSPHRASE_FILE:-}" ]; then
  [ -r "$AGENTOS_PASSPHRASE_FILE" ] || die "AGENTOS_PASSPHRASE_FILE is set but not readable: $AGENTOS_PASSPHRASE_FILE"
  AGENTOS_PASSPHRASE="$(cat "$AGENTOS_PASSPHRASE_FILE")"
fi

# A host that forgets its disk (Render Free and friends): bring the memory back from the
# person's own storage bucket before anything else touches the home. keep.py restores only into an
# empty home, so a disk that survived is never rolled back. A failure says why and goes on:
# a machine that starts fresh is better than one that does not start.
if [ -n "${BENTO_STORAGE_ENDPOINT:-}${BENTO_STORAGE_BUCKET:-}${BENTO_STORAGE_KEY_ID:-}" ]; then
  bento keep restore || say "starting without the kept memory (see the line above)"
fi

# Already configured on the volume — a restart must not need the secret again, and
# must not silently reset it either.
already=$(py -c 'from agentos import config as c; print("1" if (c.load_config().get("remote") or {}).get("enabled") else "")' 2>/dev/null || true)

if [ -n "${AGENTOS_PASSPHRASE:-}" ]; then
  say "enabling remote access"
  # Idempotent: run it every start so rotating the secret is just a restart.
  bento remote --on --passphrase "$AGENTOS_PASSPHRASE" >/dev/null \
    || die "could not enable remote access — the passphrase may be too short"
elif [ -n "$already" ]; then
  say "remote access already configured on this volume"
else
  echo >&2
  echo "AgentOS will not listen on a published port without a passphrase." >&2
  echo "The agent has a real shell, so an open port here is an open shell." >&2
  echo >&2
  echo "  docker run -d -p 8321:8321 -v bento-data:/data \\" >&2
  echo "    -e AGENTOS_PASSPHRASE='something long and unguessable' bento" >&2
  echo >&2
  echo "or, keeping it out of \`docker inspect\`:" >&2
  echo "  -e AGENTOS_PASSPHRASE_FILE=/run/secrets/bento_pass" >&2
  echo >&2
  echo "To run it truly locally instead, publish nothing and exec into it:" >&2
  echo "  docker run -d --name bento -v bento-data:/data -e AGENTOS_LOOPBACK=1 bento" >&2
  echo >&2
  die "refusing to start unreachable, rather than starting insecure"
fi

# The escape hatch, stated rather than hidden: bound to loopback the server is
# reachable only from inside the container (`docker exec … bento tui`). Useful for
# a scheduled job that never needs a browser, and it needs no passphrase because
# nothing outside can reach it.
# A machine made from another Bento (agentos/railway.py) is handed a pairing code as a setting.
# It waits for that code, so the machine that made it can pair with it as soon as it answers.
if [ -n "${BENTO_STANDBY_CODE:-}" ]; then
  bento standby wait --given || true
fi

HOST=0.0.0.0
[ -n "${AGENTOS_LOOPBACK:-}" ] && HOST=127.0.0.1

say "starting AgentOS on ${HOST}:${PORT}"
# exec, so signals reach the server and `docker stop` is a clean shutdown rather
# than a ten-second wait and a kill.
if [ -n "$PY" ]; then
  exec "$PY" -m agentos serve --host "$HOST" --port "$PORT" --no-browser "$@"
fi
exec uv run bento serve --host "$HOST" --port "$PORT" --no-browser "$@"
