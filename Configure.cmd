@echo off
chcp 65001 >nul
cd /d "%~dp0" || exit /b 1
venv\Scripts\python.exe -B -X utf8 configure.py
pause
