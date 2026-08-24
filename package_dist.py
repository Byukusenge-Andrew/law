#!/usr/bin/env python3
"""
package_dist.py — Creates portable, shareable ZIP archives for Rights Navigator release.

Outputs:
  1. dist/RightsNavigator-Full-Setup-v1.0.0.zip (Complete offline package including model weights)
  2. dist/RightsNavigator-Lite-v1.0.0.zip (Lightweight package that auto-downloads weights on first launch)
"""

import os
import sys
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
DIST_DIR = ROOT / "dist"
APP_DIR = DIST_DIR / "RightsNavigator"

def create_full_zip():
    print("[1/2] Creating Full Standalone Release Archive...")
    output_zip = DIST_DIR / "RightsNavigator-Full-Offline-v1.0.0.zip"
    if output_zip.exists():
        output_zip.unlink()

    print(f"      Zipping '{APP_DIR.name}' -> '{output_zip.name}'...")
    print("      (This includes the 2.1GB model weights for 100% offline use, please wait)...")

    # Use zipfile with ZIP_DEFLATED
    total_files = sum(1 for _ in APP_DIR.rglob("*") if _.is_file())
    count = 0
    with zipfile.ZipFile(output_zip, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=1) as zf:
        for file_path in APP_DIR.rglob("*"):
            if file_path.is_file():
                arcname = file_path.relative_to(DIST_DIR)
                zf.write(file_path, arcname)
                count += 1
                if count % 10 == 0 or count == total_files:
                    print(f"      Progress: {count}/{total_files} files packaged...")

    size_mb = output_zip.stat().st_size / (1024 * 1024)
    print(f"      [SUCCESS] Created: {output_zip.resolve()} ({size_mb:.1f} MB)")
    return output_zip

def create_lite_zip():
    print("\n[2/2] Creating Lightweight Shareable Archive (< 150MB)...")
    output_zip = DIST_DIR / "RightsNavigator-Lite-Installer-v1.0.0.zip"
    if output_zip.exists():
        output_zip.unlink()

    # Create temporary lite folder without the heavy .gguf file
    lite_temp = DIST_DIR / "RightsNavigator-Lite"
    if lite_temp.exists():
        shutil.rmtree(lite_temp, ignore_errors=True)
    
    shutil.copytree(APP_DIR, lite_temp, ignore=shutil.ignore_patterns("*.gguf"))

    # Add auto-download script into lite folder
    download_bat = lite_temp / "Download_Model_Weights.bat"
    download_bat.write_text("""@echo off
REM ============================================================
REM  Download offline model weights for Rights Navigator
REM ============================================================
cd /d "%~dp0"
if not exist "model" mkdir "model"
set "MODEL_FILE=model\\rights-navigator-q4_k_m.gguf"
set "URL=https://huggingface.co/CohereLabs/tiny-aya-global-GGUF/resolve/main/tiny-aya-global-q4_k_m.gguf"

if exist "%MODEL_FILE%" (
    echo [INFO] Model file already exists.
    pause & exit /b 0
)

echo Downloading model weights (2.1 GB)...
powershell -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%URL%' -OutFile '%MODEL_FILE%' -UserAgent 'Mozilla/5.0'"

if %ERRORLEVEL% equ 0 (
    echo.
    echo [SUCCESS] Model weights downloaded successfully!
    echo You can now double-click RightsNavigator.exe.
) else (
    echo.
    echo [ERROR] Download failed. Please check your internet connection.
)
pause
""", encoding="utf-8")

    with zipfile.ZipFile(output_zip, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in lite_temp.rglob("*"):
            if file_path.is_file():
                arcname = Path("RightsNavigator") / file_path.relative_to(lite_temp)
                zf.write(file_path, arcname)

    shutil.rmtree(lite_temp, ignore_errors=True)
    size_mb = output_zip.stat().st_size / (1024 * 1024)
    print(f"      [SUCCESS] Created: {output_zip.resolve()} ({size_mb:.1f} MB)")
    return output_zip

if __name__ == "__main__":
    if not APP_DIR.exists() or not (APP_DIR / "RightsNavigator.exe").exists():
        print("[ERROR] Standalone release directory not found at dist/RightsNavigator")
        print("Please run build_release.py first.")
        sys.exit(1)

    full_zip = create_full_zip()
    lite_zip = create_lite_zip()

    print("\n" + "=" * 60)
    print(" SHARING PACKAGES CREATED SUCCESSFULLY!")
    print("=" * 60)
    print(f" 1. Full Offline Release (Ready to run anywhere offline):")
    print(f"    {full_zip.resolve()}")
    print()
    print(f" 2. Lite Package (Fast upload/email, downloads model on setup):")
    print(f"    {lite_zip.resolve()}")
    print("=" * 60)
