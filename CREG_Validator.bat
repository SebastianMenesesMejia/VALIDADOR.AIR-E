@echo off
setlocal

cd /d "%~dp0"

if not "%~1"=="" (
    if exist ".venv\Scripts\python.exe" (
        ".venv\Scripts\python.exe" main.py %*
    ) else (
        py -3 main.py %*
    )
) else (
    if exist ".venv\Scripts\python.exe" (
        ".venv\Scripts\python.exe" launcher.py
    ) else (
        py -3 launcher.py
    )
)

exit /b %ERRORLEVEL%
