@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "venv\Scripts\pythonw.exe" (
 echo Run Install.cmd first.
 pause
 exit /b 1
)
if /i "%~1"=="--test" (
 venv\Scripts\python.exe -E -s -B -X utf8 wizard.py --test
 exit /b
)
if /i "%~1"=="--first" (
 start "" "venv\Scripts\pythonw.exe" -E -s -B -X utf8 first_run.py
 exit /b
)
start "" "venv\Scripts\pythonw.exe" -E -s -B -X utf8 wizard.py
