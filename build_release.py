#!/usr/bin/env python3
"""
build_release.py — Builds the standalone Windows Executable release for Rights Navigator.

Usage:
    venv\\Scripts\\python.exe build_release.py
"""

import os
import sys
import shutil
import subprocess
import glob
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
VENV_SCRIPTS = ROOT / "venv" / "Scripts"
PYINSTALLER_EXE = VENV_SCRIPTS / "pyinstaller.exe"
PYTHON_EXE = VENV_SCRIPTS / "python.exe"

DIST_DIR = ROOT / "dist"
BUILD_DIR = ROOT / "build"
OUT_APP_DIR = DIST_DIR / "RightsNavigator"

def clean_old_builds():
    print("[1/5] Cleaning previous build artifacts...")
    for d in [BUILD_DIR, DIST_DIR, ROOT / "RightsNavigator.spec"]:
        if d.is_dir():
            shutil.rmtree(d, ignore_errors=True)
        elif d.is_file():
            d.unlink(missing_ok=True)
    print("      Cleaned.")

def run_pyinstaller():
    print("[2/5] Compiling RightsNavigator.exe with PyInstaller...")
    cmd = [
        str(PYINSTALLER_EXE if PYINSTALLER_EXE.exists() else "pyinstaller"),
        "--name=RightsNavigator",
        "--onedir",
        "--noconsole",
        "--noconfirm",
        "--clean",
        "--collect-all", "customtkinter",
        "--collect-all", "darkdetect",
        "--add-data", f"ui{os.pathsep}ui",
        "desktop_app.py"
    ]
    print("      Running:", " ".join(cmd))
    res = subprocess.run(cmd, cwd=str(ROOT))
    if res.returncode != 0:
        print("[ERROR] PyInstaller failed with exit code:", res.returncode)
        sys.exit(1)
    print("      PyInstaller build finished.")

def bundle_assets():
    print("[3/5] Bundling database, models, and dependencies...")
    OUT_APP_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Data folder & SQLite database
    out_data = OUT_APP_DIR / "data"
    out_data.mkdir(exist_ok=True)
    db_src = ROOT / "data" / "legal_kb.db"
    if db_src.exists():
        shutil.copy2(db_src, out_data / "legal_kb.db")
        print("      Copied data/legal_kb.db")
    else:
        print("      [WARNING] data/legal_kb.db not found!")

    # 2. Model folder & GGUF model
    out_model = OUT_APP_DIR / "model"
    out_model.mkdir(exist_ok=True)
    model_src = ROOT / "model" / "rights-navigator-q4_k_m.gguf"
    if model_src.exists():
        shutil.copy2(model_src, out_model / "rights-navigator-q4_k_m.gguf")
        print(f"      Copied model/rights-navigator-q4_k_m.gguf ({model_src.stat().st_size / (1024*1024):.1f} MB)")
    else:
        print("      [WARNING] model/rights-navigator-q4_k_m.gguf not found!")

    # 3. llama-server.exe
    llama_exe = ROOT / "llama-server.exe"
    if llama_exe.exists():
        shutil.copy2(llama_exe, OUT_APP_DIR / "llama-server.exe")
        print("      Copied llama-server.exe")

    # 4. DLLs in workspace root
    dll_count = 0
    for dll in ROOT.glob("*.dll"):
        shutil.copy2(dll, OUT_APP_DIR / dll.name)
        dll_count += 1
    print(f"      Copied {dll_count} required DLL runtime files.")

    # 5. start_server.bat
    server_bat = ROOT / "start_server.bat"
    if server_bat.exists():
        shutil.copy2(server_bat, OUT_APP_DIR / "start_server.bat")
        print("      Copied start_server.bat")

    # 6. Exports directory
    (OUT_APP_DIR / "exports").mkdir(exist_ok=True)

def create_launchers_and_docs():
    print("[4/5] Creating launchers and release instructions...")

    # Run_RightsNavigator.bat
    launcher_bat = OUT_APP_DIR / "Run_RightsNavigator.bat"
    launcher_content = """@echo off
REM ============================================================
REM  Rights Navigator - Standalone Application Launcher
REM ============================================================
cd /d "%~dp0"

echo Launching Rights Navigator...
start "" "RightsNavigator.exe"
"""
    launcher_bat.write_text(launcher_content, encoding="utf-8")

    # README.txt
    readme_txt = OUT_APP_DIR / "README.txt"
    readme_content = """========================================================================
 Rights Navigator — Offline African Legal AI Assistant
========================================================================

How to Run:
1. Double-click "RightsNavigator.exe" (or "Run_RightsNavigator.bat").
2. The application will launch and automatically connect to your local model.
3. You can ask legal, labor, and compliance questions for Kenya, Nigeria, and Rwanda.

Files in this distribution:
- RightsNavigator.exe       : The main desktop application
- llama-server.exe          : Local CPU inference engine
- *.dll                     : Hardware acceleration and math libraries
- data/legal_kb.db          : SQLite legal knowledge base
- model/*.gguf              : Quantized language model weights
- start_server.bat          : Standalone script to run the inference server manually
- exports/                  : Output folder for saved chat transcripts

Fully offline. No internet connection required.
========================================================================
"""
    readme_txt.write_text(readme_content, encoding="utf-8")
    print("      Created Run_RightsNavigator.bat and README.txt.")

def verify_build():
    print("[5/5] Verifying release package...")
    exe_file = OUT_APP_DIR / "RightsNavigator.exe"
    if not exe_file.exists():
        print("[ERROR] RightsNavigator.exe was not created!")
        sys.exit(1)

    print("============================================================")
    print(" BUILD SUCCESSFUL!")
    print("============================================================")
    print(f" Standalone Application Package is ready at:")
    print(f"   {OUT_APP_DIR.resolve()}")
    print()
    print(" Executable:")
    print(f"   {exe_file.resolve()}")
    print("============================================================")

if __name__ == "__main__":
    clean_old_builds()
    run_pyinstaller()
    bundle_assets()
    create_launchers_and_docs()
    verify_build()
