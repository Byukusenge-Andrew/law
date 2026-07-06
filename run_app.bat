@echo off
REM ============================================================
REM  Rights Navigator — Desktop App Launcher
REM  Double-click this file to start the application.
REM ============================================================
SETLOCAL

SET "ROOT=%~dp0"
SET "VENV=%ROOT%venv\Scripts"
SET "PYTHON=%VENV%\python.exe"
SET "PIP=%VENV%\pip.exe"
SET "APP=%ROOT%desktop_app.py"
SET "MODEL=%ROOT%model\rights-navigator-q4_k_m.gguf"

CLS
echo.
echo  ==========================================
echo   Rights Navigator - African Legal AI
echo  ==========================================
echo.

REM Check venv exists
IF NOT EXIST "%PYTHON%" (
    echo  ERROR: Virtual environment not found.
    echo  Please run: python -m venv venv
    pause & exit /b 1
)

REM Check model exists
IF NOT EXIST "%MODEL%" (
    echo  ERROR: Model file not found at:
    echo    %MODEL%
    echo.
    echo  Place your .gguf file there and try again.
    pause & exit /b 1
)

REM Install customtkinter if missing
"%PYTHON%" -c "import customtkinter" 2>nul
IF %ERRORLEVEL% NEQ 0 (
    echo  Installing customtkinter...
    "%PIP%" install -q customtkinter
)

REM Install llama-cpp-python if missing (pre-built CPU wheel)
"%PYTHON%" -c "import llama_cpp" 2>nul
IF %ERRORLEVEL% NEQ 0 (
    echo  Installing llama-cpp-python (CPU build, ~300 MB, one-time)...
    "%PIP%" install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
)

echo  Launching Rights Navigator...
echo.
"%PYTHON%" "%APP%"

IF %ERRORLEVEL% NEQ 0 (
    echo.
    echo  Application exited with an error.
    pause
)
