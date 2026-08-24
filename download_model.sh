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
    echo "Downloading tiny-aya-global-q4_k_m.gguf (2.14 GB) from Hugging Face..."
    if command -v curl >/dev/null 2>&1; then
        curl -L "$DOWNLOAD_URL" -o "$MODEL_PATH"
    elif command -v wget >/dev/null 2>&1; then
        wget -O "$MODEL_PATH" "$DOWNLOAD_URL"
    else
        echo "Error: Neither curl nor wget was found on the system. Please install one of them." >&2
        exit 1
    fi
    echo "Download completed successfully."
fi
