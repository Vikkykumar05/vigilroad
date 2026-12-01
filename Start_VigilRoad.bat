@echo off
cd /d "%~dp0"
where pythonw >nul 2>&1
if %ERRORLEVEL%==0 (
    start "" pythonw "%~dp0run_vigilroad.py"
) else (
    python "%~dp0run_vigilroad.py"
)
