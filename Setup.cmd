@echo off
cd /d "%~dp0" || exit /b 1
python -c "import sys,tkinter; assert sys.version_info >= (3,12)" || goto fail
if not exist "venv\Scripts\python.exe" python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
venv\Scripts\python.exe -B -X utf8 test30.py || goto fail
venv\Scripts\python.exe -B -X utf8 test40.py || goto fail
venv\Scripts\python.exe -B -X utf8 test41.py || goto fail
echo Ready. Double-click Start.cmd
pause
exit /b 0
:fail
echo Check Python 3.12, Tk, package index and network.
pause
exit /b 1
