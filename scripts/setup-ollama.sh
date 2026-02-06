#!/usr/bin/env bash
set -euo pipefail

if ! command -v ollama >/dev/null 2>&1; then
  echo "Ollama CLI not found."
  echo "1) Install the Ollama macOS app from: https://ollama.com/download"
  echo "2) Open the app once to install the CLI."
  echo "3) Re-open your Terminal and re-run this script."
  exit 1
fi

echo "Ollama CLI found: $(ollama --version)"

MODEL=${1:-qwen2.5:3b}

if ! ollama list | awk '{print $1}' | grep -q "^${MODEL}$"; then
  echo "Pulling model: ${MODEL}"
  ollama pull "${MODEL}"
fi

echo "Starting model: ${MODEL}"
ollama run "${MODEL}" <<< "ready"

echo "Done. Ollama is ready for local feedback."
