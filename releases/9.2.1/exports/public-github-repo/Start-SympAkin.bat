@echo off
setlocal
set "SYMPAKIN_ROOT=%~dp0"
if "%SYMPAKIN_ROOT:~-1%"=="\" set "SYMPAKIN_ROOT=%SYMPAKIN_ROOT:~0,-1%"
set "HF_HUB_OFFLINE=1"
set "TRANSFORMERS_OFFLINE=1"

if exist "%SYMPAKIN_ROOT%\.venv\Scripts\python.exe" (
    "%SYMPAKIN_ROOT%\.venv\Scripts\python.exe" "%SYMPAKIN_ROOT%\scripts\launch_sympakin.py" --auto-port %*
) else (
    python "%SYMPAKIN_ROOT%\scripts\launch_sympakin.py" --auto-port %*
)
endlocal
