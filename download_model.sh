#!/bin/bash
# download_model.sh
# Indempotent download script for the Africa Deep Tech Challenge 2026

set -e

MODEL_DIR="model"
MODEL_FILE="rights-navigator-q4_k_m.gguf"
MODEL_PATH="$MODEL_DIR/$MODEL_FILE"
DOWNLOAD_URL="https://huggingface.co/CohereLabs/tiny-aya-global-GGUF/resolve/main/tiny-aya-global-q4_k_m.gguf"

# Ensure the model directory exists
mkdir -p "$MODEL_DIR"

echo "Checking for local model weights..."
if [ -s "$MODEL_PATH" ]; then
    echo "Model weights found at '$MODEL_PATH'. Skipping download."
else
    echo "Attempting download via download_weights.py (Google Drive / Hugging Face)..."
    if command -v python3 >/dev/null 2>&1; then
        python3 download_weights.py
    elif command -v python >/dev/null 2>&1; then
        python download_weights.py
    elif command -v curl >/dev/null 2>&1; then
        echo "Downloading base weights from Hugging Face..."
        curl -L "$DOWNLOAD_URL" -o "$MODEL_PATH"
    elif command -v wget >/dev/null 2>&1; then
        echo "Downloading base weights from Hugging Face..."
        wget -O "$MODEL_PATH" "$DOWNLOAD_URL"
    else
        echo "Error: Python, curl, or wget is required to download model weights." >&2
        exit 1
    fi
    echo "Download process completed."
fi
