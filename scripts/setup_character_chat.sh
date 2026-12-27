#!/usr/bin/env bash
set -euo pipefail

MODEL="${1:-qwen2.5:3b}"
echo "==> Setting up live local Character Chat with Ollama model: ${MODEL}"

if ! command -v ollama >/dev/null 2>&1; then
  echo "Error: ollama binary not found. Install from https://ollama.com"
  exit 1
fi

if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  echo "==> Starting ollama serve in background..."
  nohup ollama serve >/tmp/voxforge_ollama.log 2>&1 &
  sleep 2
fi

echo "==> Pulling ${MODEL}..."
ollama pull "$MODEL"
echo "Done! Open VoxForge Studio -> Character Chat tab to talk with any voice live."
