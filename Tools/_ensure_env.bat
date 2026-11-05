@echo off
setlocal enabledelayedexpansion
rem _ensure_env.bat — создаёт ПОЛНОСТЬЮ АВТОНОМНУЮ среду Python внутри ai_env.
rem В отличие от обычного "python -m venv", здесь используется официальный
rem "Embeddable Package" с python.org — он НЕ зависит от того, что установлено
rem на конкретном компьютере, поэтому получившуюся ai_env можно свободно
rem копировать между флешками и на любой другой компьютер, включая ноутбук
rem для постоянной установки.

if exist "%~dp0ai_env\python.exe" exit /b 0

echo ===================================================
echo   ПЕРВЫЙ ЗАПУСК: ПОЛНОСТЬЮ АВТОНОМНАЯ СРЕДА PYTHON
echo ===================================================
echo Скачиваю портативный Python (~11 МБ), который не зависит от того,
echo что установлено на этом компьютере. Интернет нужен только сейчас,
echo один раз — дальше среда работает полностью автономно.
echo.

set "PYVER=3.11.9"
set "PYZIP=python-%PYVER%-embed-amd64.zip"
set "PYURL=https://www.python.org/ftp/python/%PYVER%/%PYZIP%"
set "ENVDIR=%~dp0ai_env"

powershell -NoProfile -Command "try { Invoke-WebRequest -Uri '%PYURL%' -OutFile '%TEMP%\%PYZIP%' -UseBasicParsing } catch { exit 1 }"
if errorlevel 1 (
    echo [ОШИБКА] Не удалось скачать Python. Проверьте интернет-соединение.
    pause
    exit /b 1
)

mkdir "%ENVDIR%" 2>nul
powershell -NoProfile -Command "Expand-Archive -Path '%TEMP%\%PYZIP%' -DestinationPath '%ENVDIR%' -Force"
del "%TEMP%\%PYZIP%" 2>nul

if not exist "%ENVDIR%\python.exe" (
    echo [ОШИБКА] Не удалось распаковать Python.
    pause
    exit /b 1
)

rem В "голом" embeddable Python по умолчанию выключена поддержка site-packages
rem (иначе pip-пакеты не будут импортироваться) — включаем её правкой файла *._pth
for %%f in ("%ENVDIR%\python*._pth") do (
    powershell -NoProfile -Command "(Get-Content '%%f') -replace '#import site','import site' | Set-Content '%%f'"
)

echo Скачиваю и устанавливаю pip внутрь автономной среды...
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile '%TEMP%\get-pip.py' -UseBasicParsing } catch { exit 1 }"
if errorlevel 1 (
    echo [ОШИБКА] Не удалось скачать get-pip.py.
    pause
    exit /b 1
)
"%ENVDIR%\python.exe" "%TEMP%\get-pip.py" --no-warn-script-location
del "%TEMP%\get-pip.py" 2>nul

if not exist "%ENVDIR%\Scripts\pip.exe" (
    echo [ОШИБКА] pip не установился корректно.
    pause
    exit /b 1
)

echo.
echo Готово! Автономная среда создана в папке ai_env.
echo Она не зависит от Python на этом компьютере — можно свободно
echo копировать всю папку на другую флешку или на другой компьютер.
echo.
exit /b 0
