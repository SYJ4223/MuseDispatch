@echo off
cd /d "%~dp0" || exit /b 1
if not exist "venv\Scripts\python.exe" (
 echo Run Setup.cmd first.
 pause
 exit /b 1
)
venv\Scripts\python.exe -B -X utf8 open_dispatch.py --desk
if errorlevel 1 pause
