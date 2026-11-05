@echo off
chcp 65001 > nul
call "%~dp0_ensure_env.bat"
if errorlevel 1 exit /b 1
"%~dp0ai_env\python.exe" "%~dp0MediaTranscriber.py"
pause
