@echo off
chcp 65001 > nul
rem Launcher.bat живёт ОДИН в корне флешки. Все остальные файлы —
rem скрипты, ai_env, core_paths.py — лежат в подпапке "Tools".
set "TOOLS_DIR=%~dp0Tools\"

if not exist "%TOOLS_DIR%_ensure_env.bat" (
    echo ===================================================
    echo [ОШИБКА] Не найдена папка "Tools" рядом с Launcher.bat,
    echo либо в ней нет файла _ensure_env.bat.
    echo [ERROR] Folder "Tools" with _ensure_env.bat not found
    echo next to Launcher.bat. Copy the "Tools" folder here.
    echo ===================================================
    pause
    exit /b 1
)

rem Язык интерфейса: Tools\lang.txt (пункт L) или язык Windows; тексты меню — Tools\_lang_<код>.bat
if exist "%TOOLS_DIR%_lang.bat" (call "%TOOLS_DIR%_lang.bat") else (call :texts_ru)

call "%TOOLS_DIR%_ensure_env.bat"
if errorlevel 1 (
    echo.
    echo %L_ERR_ENV%
    pause
    exit /b 1
)

rem Тихая проверка обновлений (до 3 с; нет интернета — молча продолжаем)
set "VER=?"
if exist "%TOOLS_DIR%VERSION" set /p VER=<"%TOOLS_DIR%VERSION"
set "UPD_FILE=%TEMP%\eait_update_check.txt"
"%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%Updater.py" check > "%UPD_FILE%" 2>nul

:menu
cls
echo ===================================================
echo         %L_TITLE%  (%L_VERSION% %VER%)
echo ===================================================
type "%UPD_FILE%" 2>nul
echo   1 - %L_M1%
echo   2 - %L_M2%
echo   3 - %L_M3%
echo   4 - %L_M4%
echo   5 - %L_M5%
echo   6 - %L_M6%
echo   7 - %L_M7%
echo   8 - %L_M8%
echo   9 - %L_M9%
echo   U - %L_MU%
echo   L - %L_ML%
echo   0 - %L_M0%
echo ===================================================
echo.
set "choice="
set /p choice="%L_PROMPT%"

if "%choice%"=="1" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%OfficeConverter.py"
if "%choice%"=="2" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%OfficeToPDF.py"
if "%choice%"=="3" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%MediaTranscriber.py"
if "%choice%"=="4" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%ContextMerger.py"
if "%choice%"=="5" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%Anonymizer.py"
if "%choice%"=="6" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%CADtoMD.py"
if "%choice%"=="7" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%Downloader.py"
if "%choice%"=="8" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%PhotoTools.py"
if "%choice%"=="9" call :update_ytdlp
if /i "%choice%"=="L" goto choose_lang
rem Обновление заменяет и сам Launcher.bat: блок в скобках читается целиком до запуска, после него сразу выход
if /i "%choice%"=="U" ( "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%Updater.py" update & echo. & pause & exit /b 0 )
if "%choice%"=="0" exit /b 0

echo.
pause
goto menu

:choose_lang
rem Выбор сохраняется в Tools\lang.txt; затем тексты меню перечитываются
"%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%i18n.py" choose
set "EAIT_LANG="
call "%TOOLS_DIR%_lang.bat"
goto menu

:update_ytdlp
echo.
echo %L_YTDLP_UPD%
"%TOOLS_DIR%ai_env\python.exe" -m pip install --upgrade yt-dlp imageio-ffmpeg --no-cache-dir
echo.
echo %L_DONE%
exit /b 0

:texts_ru
rem Запасные тексты, если в Tools нет файлов языков (старая версия папки Tools)
set "L_ERR_ENV=[ОШИБКА] Настройка среды не завершилась успешно. Смотрите сообщение выше."
set "L_TITLE=ПОРТАТИВНАЯ ИНЖЕНЕРНАЯ ЭКОСИСТЕМА"
set "L_VERSION=версия"
set "L_M1=Офисный конвертер (Word/Excel/PPTX/PDF -^> Markdown, без MS Office)"
set "L_M2=PDF-комбайн с сохранением форматирования (LibreOffice / MS Office)"
set "L_M3=Расшифровщик видео/аудио (Whisper)"
set "L_M4=Сборщик контекста для Claude (склейка .md/.txt в Тома)"
set "L_M5=Анонимизатор персональных данных"
set "L_M6=Конвертер чертежей AutoCAD (DXF/DWG)"
set "L_M7=Медиа: скачать (YouTube/VK/TikTok), обрезать, звук, размер кадра, стабилизация"
set "L_M8=Фото: HEIC-^>JPG, дубликаты, переименование по дате съёмки"
set "L_M9=Обновить yt-dlp и ffmpeg (если видео не скачиваются или не обрабатываются)"
set "L_MU=Проверить и установить обновление набора"
set "L_ML=Язык / Language"
set "L_M0=Выход"
set "L_PROMPT=Выберите пункт: "
set "L_YTDLP_UPD=Обновляю yt-dlp и ffmpeg до последних версий..."
set "L_DONE=Готово."
exit /b 0
