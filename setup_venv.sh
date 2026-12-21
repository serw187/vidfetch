#!/usr/bin/env bash
# setup_venv.sh — Linux/macOS
set -euo pipefail

echo "==> Checking for uv..."
if ! command -v uv &>/dev/null; then
    echo "uv not found. Installing via official installer..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    source "$HOME/.local/bin/env"
fi

echo "==> Creating virtualenv and installing dependencies..."
uv sync --all-extras

echo "==> Done. Activate with:  source .venv/bin/activate"
