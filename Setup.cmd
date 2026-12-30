@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "PYTHONHOME="
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "V=venv\Scripts\python.exe"
if /i "%~1"=="--detect" goto detect
if exist "%V%" goto check
call :findpy
if defined PY goto create
echo Python 3.12 with Tk is required.
where winget.exe >nul 2>&1 || goto missing
choice /m "Install Python 3.12 for this user via Windows Package Manager"
if errorlevel 2 goto missing
winget.exe install --id Python.Python.3.12 --exact --scope user --source winget || goto missing
call :findpy
if not defined PY goto missing
:create
echo [1/3] Creating an isolated Python environment...
%PY% -m venv venv || goto fail
:check
"%V%" -c "import sys,tkinter; assert sys.version_info[:2] >= (3,12)" || goto fail
echo [2/3] Installing project dependencies...
"%V%" -m pip install -r requirements.txt || goto fail
echo [3/3] Testing local components...
for %%T in (test30.py test40.py test41.py test42.py test43.py test50.py test51.py test61.py) do "%V%" -B -X utf8 %%T || goto fail
echo Ready.
if /i "%~1"=="--wizard" exit /b 0
pause
exit /b 0
:detect
call :findpy
if defined PY exit /b 0
exit /b 1
:findpy
set "PY="
py.exe -3.12 -c "import tkinter,venv" >nul 2>&1 && set "PY=py.exe -3.12"
if defined PY exit /b 0
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    exit /b 0
)
python.exe -c "import sys,tkinter,venv; assert sys.version_info[:2] >= (3,12)" >nul 2>&1 && set "PY=python.exe"
exit /b 0
:missing
echo Install Python 3.12 with Tk and pip from https://www.python.org/downloads/windows/ and retry.
:fail
echo Setup incomplete. Check Python, network and the errors above.
if /i not "%~1"=="--wizard" pause
exit /b 1
