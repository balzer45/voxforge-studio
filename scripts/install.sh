#!/usr/bin/env bash
set -euo pipefail

# Portable one-command Linux installer for VoxForge Studio v0.2.0
# Usage: ./scripts/install.sh [--with-studio-hq]

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WITH_HQ=0
for arg in "$@"; do
  [ "$arg" = "--with-studio-hq" ] && WITH_HQ=1
done

if ! command -v uv >/dev/null 2>&1; then
  echo "==> Installing uv..."
  python3 -m pip install --user --break-system-packages uv
  export PATH="${HOME}/.local/bin:${PATH}"
fi

echo "==> Creating Python 3.12 virtual environment..."
uv venv --python 3.12 "$ROOT_DIR/.venv"

echo "==> Installing VoxForge Studio core dependencies..."
uv pip install --python "$ROOT_DIR/.venv/bin/python" -r "$ROOT_DIR/requirements.txt"
uv pip install --python "$ROOT_DIR/.venv/bin/python" --no-deps --no-build-isolation -e "$ROOT_DIR"

echo "==> Downloading Kokoro-82M ONNX model assets..."
mkdir -p "$ROOT_DIR/models/kokoro"
curl -fSL -o "$ROOT_DIR/models/kokoro/kokoro-v1.0.onnx" \
  https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -fSL -o "$ROOT_DIR/models/kokoro/voices-v1.0.bin" \
  https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin

if [ "$WITH_HQ" -eq 1 ]; then
  echo "==> Installing optional Studio HQ Engine (Qwen3-TTS 1.7B VoiceDesign)..."
  "$ROOT_DIR/scripts/install_studio_hq.sh"
fi

echo ""
echo "VoxForge Studio installed! Run: ./start.sh --open"
