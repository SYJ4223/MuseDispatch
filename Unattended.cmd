@echo off
cd /d "%~dp0" || exit /b 1
if not exist "venv\Scripts\pythonw.exe" (
 echo Run Install.cmd first.
 pause
 exit /b 1
)
start "" "venv\Scripts\pythonw.exe" -E -s -B "unattended.py"
