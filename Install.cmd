@echo off
setlocal
cd /d "%~dp0" || exit /b 1
call Setup.cmd --wizard || exit /b 1
if /i "%~1"=="--test" (
 call Connect.cmd --test
) else (
 call Connect.cmd --first
)
