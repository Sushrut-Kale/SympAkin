@echo off
setlocal
set "SYMPAKIN_ROOT=%~dp0"
if "%SYMPAKIN_ROOT:~-1%"=="\" set "SYMPAKIN_ROOT=%SYMPAKIN_ROOT:~0,-1%"
if exist "%SYMPAKIN_ROOT%\.venv\Scripts\python.exe" (
    "%SYMPAKIN_ROOT%\.venv\Scripts\python.exe" -m companion.launcher check
) else (
    python -m companion.launcher check
)
endlocal
