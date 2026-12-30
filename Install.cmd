@echo off
setlocal
cd /d "%~dp0" || exit /b 1
call Setup.cmd --wizard || exit /b 1
call Connect.cmd %1
