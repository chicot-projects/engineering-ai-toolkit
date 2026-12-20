@echo off
setlocal enabledelayedexpansion
rem _ensure_env.bat — создаёт ПОЛНОСТЬЮ АВТОНОМНУЮ среду Python внутри ai_env.
rem В отличие от обычного "python -m venv", здесь используется официальный
rem "Embeddable Package" с python.org — он НЕ зависит от того, что установлено
rem на конкретном компьютере, поэтому получившуюся ai_env можно свободно
rem копировать между флешками и на любой другой компьютер, включая ноутбук
rem для постоянной установки.

if exist "%~dp0ai_env\python.exe" exit /b 0

rem Тексты на языке интерфейса (если утилиту запустили не из Launcher.bat)
if not defined L_ENV_TITLE if exist "%~dp0_lang.bat" call "%~dp0_lang.bat"

echo ===================================================
echo   %L_ENV_TITLE%
echo ===================================================
echo %L_ENV_1%
echo %L_ENV_2%
echo %L_ENV_3%
echo.

set "PYVER=3.11.9"
set "PYZIP=python-%PYVER%-embed-amd64.zip"
set "PYURL=https://www.python.org/ftp/python/%PYVER%/%PYZIP%"
set "ENVDIR=%~dp0ai_env"

powershell -NoProfile -Command "try { Invoke-WebRequest -Uri '%PYURL%' -OutFile '%TEMP%\%PYZIP%' -UseBasicParsing } catch { exit 1 }"
if errorlevel 1 (
    echo %L_ENV_ERR_PY%
    pause
    exit /b 1
)

mkdir "%ENVDIR%" 2>nul
powershell -NoProfile -Command "Expand-Archive -Path '%TEMP%\%PYZIP%' -DestinationPath '%ENVDIR%' -Force"
del "%TEMP%\%PYZIP%" 2>nul

if not exist "%ENVDIR%\python.exe" (
    echo %L_ENV_ERR_UNZIP%
    pause
    exit /b 1
)

rem В "голом" embeddable Python по умолчанию выключена поддержка site-packages
rem (иначе pip-пакеты не будут импортироваться) — включаем её правкой файла *._pth
for %%f in ("%ENVDIR%\python*._pth") do (
    powershell -NoProfile -Command "(Get-Content '%%f') -replace '#import site','import site' | Set-Content '%%f'"
)

echo %L_ENV_PIP%
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile '%TEMP%\get-pip.py' -UseBasicParsing } catch { exit 1 }"
if errorlevel 1 (
    echo %L_ENV_ERR_GETPIP%
    pause
    exit /b 1
)
"%ENVDIR%\python.exe" "%TEMP%\get-pip.py" --no-warn-script-location
del "%TEMP%\get-pip.py" 2>nul

if not exist "%ENVDIR%\Scripts\pip.exe" (
    echo %L_ENV_ERR_PIP%
    pause
    exit /b 1
)

echo.
echo %L_ENV_DONE1%
echo %L_ENV_DONE2%
echo %L_ENV_DONE3%
echo.
exit /b 0
