@echo off
setlocal
cd /d "%~dp0"
if errorlevel 1 goto :error

set "PYTHON=%~dp0venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo ERROR: Project Python environment not found: "%PYTHON%"
    echo Create it with: py -3.13 -m venv venv
    goto :error
)

echo Installing model download helper...
"%PYTHON%" -m pip install --upgrade huggingface-hub
if errorlevel 1 goto :error

echo.
echo Updating llama-cpp-python (new models need a new version)...
"%PYTHON%" -m pip install --upgrade llama-cpp-python --only-binary=:all: --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
if errorlevel 1 goto :error

echo.
"%PYTHON%" "%~dp0download_llm.py"
if errorlevel 1 goto :error

echo.
echo Model setup completed successfully.
pause
exit /b 0

:error
echo.
echo ERROR: Model setup did not complete. Review the error above and retry.
pause
exit /b 1