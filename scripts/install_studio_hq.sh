#!/usr/bin/env bash
set -euo pipefail

# Chunk 2 Installer: Studio HQ Engine (Qwen3-TTS-12Hz-1.7B-VoiceDesign)
# Uses CPU PyTorch wheels so it runs reliably on 30GB RAM without hitting
# GTX 1050 Ti 4GB VRAM / Pascal SM 6.1 wheel incompatibilities.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT_DIR/.venv/bin/python"
UV="${UV_BIN:-$(command -v uv || echo "$HOME/.local/bin/uv")}"

if [ ! -x "$PYTHON" ]; then
  echo "Error: Virtual environment not found at $ROOT_DIR/.venv"
  exit 1
fi

echo "==> Installing CPU PyTorch + qwen-tts into .venv..."
"$UV" pip install --python "$PYTHON" --index-url https://download.pytorch.org/whl/cpu torch
"$UV" pip install --python "$PYTHON" qwen-tts transformers accelerate

echo "==> Pre-downloading Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign weights..."
"$PYTHON" -c "
from huggingface_hub import snapshot_download
path = snapshot_download('Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign')
print('Downloaded Studio HQ model to:', path)
"

echo ""
echo "Studio HQ (Chunk 2) is ready! Restart VoxForge Studio and choose 'Studio HQ (Qwen3-TTS)'."
