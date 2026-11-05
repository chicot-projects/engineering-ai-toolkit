@echo off
chcp 65001 > nul
call "%~dp0_ensure_env.bat"
if errorlevel 1 exit /b 1

rem Авто-доставка/обновление yt-dlp и связанных модулей — строго в общую ai_env
"%~dp0ai_env\python.exe" -m pip install yt-dlp imageio-ffmpeg curl-cffi --no-cache-dir --quiet

"%~dp0ai_env\python.exe" "%~dp0Downloader.py"
pause
