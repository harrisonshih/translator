#!/usr/bin/env bash
# Sets up local dependencies for translator:
#   - Homebrew packages: whisper-cpp, ffmpeg
#   - Downloads the ggml-large-v3 whisper model into ./models/
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODELS_DIR="$PROJECT_ROOT/models"
MODEL_FILE="$MODELS_DIR/ggml-large-v3.bin"
MODEL_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3.bin"

echo "== translator setup =="

if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew not found. Install it from https://brew.sh, then re-run this script."
  echo "Required packages: whisper-cpp ffmpeg"
else
  echo "-- Installing whisper-cpp and ffmpeg via Homebrew --"
  brew install whisper-cpp ffmpeg
fi

mkdir -p "$MODELS_DIR"

if [ -f "$MODEL_FILE" ]; then
  echo "Model already present at $MODEL_FILE"
else
  echo "-- Downloading ggml-large-v3 model (this is several GB) --"
  if command -v curl >/dev/null 2>&1; then
    curl -L -o "$MODEL_FILE" "$MODEL_URL"
  else
    echo "curl not found. Download manually:"
    echo "  $MODEL_URL"
    echo "  -> $MODEL_FILE"
  fi
fi

echo "== setup complete =="
echo "Next: cp .env.example .env and set ANTHROPIC_API_KEY"
