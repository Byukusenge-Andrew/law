@echo off
REM ============================================================
REM  Rights Navigator — llama-server Launcher (Windows)
REM  Starts the local inference server on port 8080
REM ============================================================

SET MODEL=model\rights-navigator-q4_k_m.gguf
SET PORT=8080
SET CTX=4096
SET THREADS=4

IF NOT EXIST "%MODEL%" (
    echo.
    echo  ERROR: Model file not found at: %MODEL%
    echo  Please place your GGUF file at:
    echo    %CD%\%MODEL%
    echo.
    pause
    exit /b 1
)

echo.
echo  ==============================================
echo   Rights Navigator - Local AI Legal Assistant
echo  ==============================================
echo   Model  : %MODEL%
echo   Port   : %PORT%
echo   Context: %CTX% tokens
echo  ==============================================
echo.
echo  Once started, open: http://localhost:%PORT%
echo  Then in another terminal run: python app.py
echo.

REM Try llama-server from PATH first, then common locations
WHERE llama-server >nul 2>&1
IF %ERRORLEVEL% EQU 0 (
    llama-server --model %MODEL% --port %PORT% --ctx-size %CTX% --threads %THREADS% --host 0.0.0.0
) ELSE IF EXIST "llama-server.exe" (
    llama-server.exe --model %MODEL% --port %PORT% --ctx-size %CTX% --threads %THREADS% --host 0.0.0.0
) ELSE (
    echo  ERROR: llama-server.exe not found.
    echo.
    echo  Download it from:
    echo    https://github.com/ggml-org/llama.cpp/releases
    echo.
    echo  Look for: llama-b*-bin-win-cpu-x64.zip  [CPU only]
    echo       or   llama-b*-bin-win-cuda-*.zip    [NVIDIA GPU]
    echo.
    echo  Extract and place llama-server.exe in:
    echo    %CD%\
    echo.
    pause
)
