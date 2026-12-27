#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOST="${VOXFORGE_HOST:-127.0.0.1}"
PORT="${VOXFORGE_PORT:-7860}"
OPEN_BROWSER=0
EXTRA_ARGS=()

for arg in "$@"; do
  if [ "$arg" = "--open" ]; then
    OPEN_BROWSER=1
  else
    EXTRA_ARGS+=("$arg")
  fi
done

URL="http://${HOST}:${PORT}"
echo "🎙️  Starting VoxForge Studio v0.2.0 on ${URL}"

export HF_HUB_OFFLINE="${HF_HUB_OFFLINE:-1}"
export TRANSFORMERS_OFFLINE="${TRANSFORMERS_OFFLINE:-1}"

if [ "$OPEN_BROWSER" -eq 1 ] && command -v xdg-open >/dev/null 2>&1; then
  (
    for _ in $(seq 1 40); do
      if curl -fsS "${URL}/api/health" >/dev/null 2>&1; then
        xdg-open "$URL" >/dev/null 2>&1 || true
        break
      fi
      sleep 0.25
    done
  ) &
fi

exec "$ROOT_DIR/.venv/bin/voxforge" serve --host "$HOST" --port "$PORT" "${EXTRA_ARGS[@]}"
