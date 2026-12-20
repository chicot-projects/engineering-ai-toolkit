@echo off
chcp 65001 > nul
if not defined L_PDF_SETUP if exist "%~dp0_lang.bat" call "%~dp0_lang.bat"
call "%~dp0_ensure_env.bat"
if errorlevel 1 exit /b 1

rem comtypes ставится как ЗАПАСНОЙ вариант (на случай, если MS Office всё же
rem стоит на компьютере) — основной движок конвертации теперь LibreOffice,
rem который не требует никакого MS Office вообще.
if not exist "%~dp0ai_env\Lib\site-packages\comtypes" (
    echo ===================================================
    echo %L_PDF_SETUP%
    echo ===================================================
    "%~dp0ai_env\python.exe" -m pip install comtypes pypdf pillow pillow-heif --no-cache-dir
    echo.
)

"%~dp0ai_env\python.exe" "%~dp0OfficeToPDF.py"
pause
