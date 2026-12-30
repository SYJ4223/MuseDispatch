@echo off
cd /d "%~dp0" || exit /b 1
venv\Scripts\python.exe -B -X utf8 open_dispatch.py --check || goto fail
echo 1 Progress   2 Local approval   3 CLI   4 Check   5 Viewer code   6 Exit
choice /c 123456 /n
if errorlevel 6 exit /b
if errorlevel 5 (
 start "" notepad.exe "%CD%\viewer.txt"
 exit /b
)
if errorlevel 4 goto check
if errorlevel 3 goto cli
if errorlevel 2 goto panel
start "" "venv\Scripts\pythonw.exe" -B progress.pyw
exit /b
:panel
start "" "venv\Scripts\pythonw.exe" -B panel.py
exit /b
:cli
venv\Scripts\python.exe -B -X utf8 client.py
exit /b
:check
venv\Scripts\python.exe -B -X utf8 check.py
:fail
pause
