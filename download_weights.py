#!/usr/bin/env python3
"""
download_weights.py — Automated GGUF Model Weights Downloader.
Downloads the fine-tuned rights-navigator-q4_k_m.gguf model from Google Drive
with automatic fallback to Hugging Face base weights.
"""

import os
import sys
import re
import urllib.request
import urllib.parse
import http.cookiejar

GDRIVE_FILE_ID = "1EOzR-8KOoKiV6hDJWNQ0oMUsJDuMUiA1"
HF_FALLBACK_URL = "https://huggingface.co/CohereLabs/tiny-aya-global-GGUF/resolve/main/tiny-aya-global-q4_k_m.gguf"
OUTPUT_DIR = "model"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "rights-navigator-q4_k_m.gguf")


def format_size(bytes_num):
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_num < 1024.0:
            return f"{bytes_num:.2f} {unit}"
        bytes_num /= 1024.0
    return f"{bytes_num:.2f} TB"


def download_with_progress(url, destination, headers=None, opener=None):
    if headers is None:
        headers = {"User-Agent": "Mozilla/5.0"}
    
    req = urllib.request.Request(url, headers=headers)
    open_func = opener.open if opener else urllib.request.urlopen
    
    with open_func(req, timeout=120) as response, open(destination, "wb") as out_file:
        total_size = response.headers.get("Content-Length")
        total_size = int(total_size) if total_size else None
        
        downloaded = 0
        chunk_size = 1024 * 1024  # 1 MB chunks
        print(f"Downloading to: {destination}")
        
        while True:
            chunk = response.read(chunk_size)
            if not chunk:
                break
            out_file.write(chunk)
            downloaded += len(chunk)
            
            if total_size:
                percent = (downloaded / total_size) * 100
                progress_bar = "#" * int(percent // 2) + "-" * (50 - int(percent // 2))
                sys.stdout.write(f"\r[{progress_bar}] {percent:.1f}% ({format_size(downloaded)} / {format_size(total_size)})")
            else:
                sys.stdout.write(f"\rDownloaded: {format_size(downloaded)}...")
            sys.stdout.flush()
    print("\nDownload complete!")


def download_from_gdrive(file_id, destination):
    print(f"Attempting to download fine-tuned model from Google Drive (ID: {file_id})...")
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    
    base_url = f"https://drive.google.com/uc?export=download&id={file_id}"
    req = urllib.request.Request(base_url, headers={"User-Agent": "Mozilla/5.0"})
    
    with opener.open(req) as resp:
        content_type = resp.headers.get("Content-Type", "")
        # If direct stream
        if "text/html" not in content_type:
            with open(destination, "wb") as f:
                while chunk := resp.read(1024 * 1024):
                    f.write(chunk)
            return True
            
        html = resp.read().decode("utf-8", errors="ignore")
    
    # Look for confirm token in HTML
    confirm_match = re.search(r'confirm=([0-9A-Za-z_]+)', html)
    if not confirm_match:
        confirm_match = re.search(r'name="confirm" value="([0-9A-Za-z_]+)"', html)
        
    confirm_token = confirm_match.group(1) if confirm_match else "t"
    download_url = f"https://drive.google.com/uc?export=download&confirm={confirm_token}&id={file_id}"
    
    try:
        download_with_progress(download_url, destination, opener=opener)
        # Verify file is not empty or tiny html error page
        if os.path.exists(destination) and os.path.getsize(destination) > 100 * 1024 * 1024:
            return True
    except Exception as e:
        print(f"Google Drive download interrupted: {e}")
        
    return False


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    if os.path.exists(OUTPUT_FILE) and os.path.getsize(OUTPUT_FILE) > 500 * 1024 * 1024:
        print(f"Model already exists at {OUTPUT_FILE} ({format_size(os.path.getsize(OUTPUT_FILE))}). Skipping download.")
        return 0

    print("=" * 60)
    print(" Rights Navigator — Automatic Model Weights Downloader")
    print("=" * 60)

    # 1. Try Google Drive first
    success = False
    try:
        success = download_from_gdrive(GDRIVE_FILE_ID, OUTPUT_FILE)
    except Exception as e:
        print(f"Notice: Google Drive download encountered error: {e}")

    # 2. If GDrive failed (e.g. quota limit), fallback to Hugging Face base weights
    if not success or not os.path.exists(OUTPUT_FILE) or os.path.getsize(OUTPUT_FILE) < 100 * 1024 * 1024:
        print("\nGoogle Drive download could not be completed.")
        print(f"Falling back to Hugging Face weights:\n{HF_FALLBACK_URL}...")
        try:
            download_with_progress(HF_FALLBACK_URL, OUTPUT_FILE)
        except Exception as e:
            print(f"\nERROR: Download failed: {e}")
            print(f"\nPlease manually download the GGUF model and place it at:\n{os.path.abspath(OUTPUT_FILE)}")
            return 1

    print(f"\nModel ready at: {OUTPUT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
