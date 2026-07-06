@echo off
REM ============================================================
REM  Rights Navigator — Standalone Production Build Pipeline
REM  Downloads model, installs packaging tools, obfuscates,
REM  and packages into a standalone folder (dist\RightsNavigator).
REM ============================================================
SETLOCAL EnableDelayedExpansion

SET "ROOT=%~dp0"
SET "VENV=%ROOT%venv\Scripts"
SET "PYTHON=%VENV%\python.exe"
SET "PIP=%VENV%\pip.exe"
SET "MODEL_DIR=%ROOT%model"
SET "MODEL_FILE=rights-navigator-q4_k_m.gguf"
SET "MODEL_PATH=%MODEL_DIR%\%MODEL_FILE%"
SET "DOWNLOAD_URL=https://huggingface.co/CohereLabs/tiny-aya-global-GGUF/resolve/main/tiny-aya-global-q4_k_m.gguf"

echo.
echo ============================================================
echo  1. Checking and Pulling Model Weights
echo ============================================================
IF NOT EXIST "%MODEL_DIR%" (
    mkdir "%MODEL_DIR%"
)

IF EXIST "%MODEL_PATH%" (
    echo [INFO] Model weights found at: %MODEL_PATH%
    echo [INFO] Skipping download.
) ELSE (
    echo [INFO] Model file NOT found.
    echo [INFO] Downloading tiny-aya-global-q4_k_m.gguf (2.14 GB) from Hugging Face...
    echo [INFO] This might take a few minutes depending on your internet speed.
    powershell -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%DOWNLOAD_URL%' -OutFile '%MODEL_PATH%' -UserAgent 'Mozilla/5.0'"
    if !ERRORLEVEL! NEQ 0 (
        echo [ERROR] Model download failed. Check your internet connection.
        pause & exit /b 1
    )
    echo [SUCCESS] Model weights downloaded successfully.
)

echo.
echo ============================================================
echo  2. Setting Up Build Dependencies
echo ============================================================
"%PYTHON%" -c "import PyInstaller" 2>nul
if !ERRORLEVEL! NEQ 0 (
    echo Installing PyInstaller...
    "%PIP%" install -q pyinstaller
)

"%PYTHON%" -c "import pyarmor" 2>nul
if !ERRORLEVEL! NEQ 0 (
    echo Installing PyArmor...
    "%PIP%" install -q pyarmor
)

echo.
echo ============================================================
echo  3. Obfuscating Code to Prevent Reverse Engineering
echo ============================================================
REM Clean previous builds
if exist "%ROOT%obf_dist" rd /s /q "%ROOT%obf_dist"
if exist "%ROOT%dist" rd /s /q "%ROOT%dist"
if exist "%ROOT%build" rd /s /q "%ROOT%build"

echo Obfuscating python code using PyArmor...
REM PyArmor 8+ uses 'gen' command, PyArmor 7 uses 'obfuscate'. We check and run.
"%PYTHON%" -m pyarmor.cli gen --output "%ROOT%obf_dist" desktop_app.py 2>nul
if !ERRORLEVEL! NEQ 0 (
    echo Falling back to PyArmor 7 syntax...
    "%PYTHON%" -m pyarmor obfuscate --output "%ROOT%obf_dist" desktop_app.py
)

echo [SUCCESS] Source code obfuscation completed.

echo.
echo ============================================================
echo  4. Compiling Executable using PyInstaller
echo ============================================================
REM We compile using PyInstaller on the obfuscated output to prevent decompilers.
REM We also supply an encryption key for PyInstaller's internal package extraction.
cd "%ROOT%"
"%VENV%\pyinstaller" --name=RightsNavigator --noconfirm --clean --onedir --noconsole --key=RightsNavSecureKey2026 "%ROOT%obf_dist\desktop_app.py"

if !ERRORLEVEL! NEQ 0 (
    echo [ERROR] PyInstaller compilation failed.
    pause & exit /b 1
)

echo.
echo ============================================================
echo  5. Bundling Assets and RAG Database
echo ============================================================
SET "OUT_DIR=%ROOT%dist\RightsNavigator"

echo Copying required assets...
xcopy "%ROOT%ui" "%OUT_DIR%\ui" /E /I /Y >nul
xcopy "%ROOT%data" "%OUT_DIR%\data" /E /I /Y >nul
xcopy "%ROOT%model" "%OUT_DIR%\model" /E /I /Y >nul

echo Copying llama-server binaries and launchers...
copy "%ROOT%llama-server.exe" "%OUT_DIR%\" /Y >nul
copy "%ROOT%*.dll" "%OUT_DIR%\" /Y >nul
copy "%ROOT%start_server.bat" "%OUT_DIR%\" /Y >nul

REM Create the user launch bat inside final folder
(
echo @echo off
echo echo Starting Rights Navigator release...
echo start start_server.bat
echo timeout /t 3 /nobreak ^>nul
echo start RightsNavigator.exe
) > "%OUT_DIR%\Run_RightsNavigator.bat"

echo.
echo ============================================================
echo  BUILD COMPLETED SUCCESSFULLY!
echo ============================================================
echo  Standalone release folder created at:
echo    %OUT_DIR%
echo.
echo  Double-click "%OUT_DIR%\Run_RightsNavigator.bat" to launch.
echo ============================================================
pause
