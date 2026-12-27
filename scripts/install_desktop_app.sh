#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_DIR="${HOME}/.local/share/applications"
BIN_DIR="${HOME}/.local/bin"
TEMPLATE="$ROOT_DIR/assets/voxforge-studio.desktop.template"
DESKTOP_OUT="$APP_DIR/voxforge-studio.desktop"

mkdir -p "$APP_DIR" "$BIN_DIR"
sed "s|{{ROOT_DIR}}|${ROOT_DIR}|g" "$TEMPLATE" > "$DESKTOP_OUT"
chmod +x "$DESKTOP_OUT"
ln -sf "$ROOT_DIR/.venv/bin/voxforge" "$BIN_DIR/voxforge"

echo "Installed desktop launcher: $DESKTOP_OUT"
echo "Installed CLI symlink:      $BIN_DIR/voxforge"
echo "Launch anytime with: voxforge serve  OR  from your app menu: VoxForge Studio"
