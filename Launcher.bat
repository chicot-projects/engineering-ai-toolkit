@echo off
chcp 65001 > nul
rem Launcher.bat живёт ОДИН в корне флешки. Все остальные файлы —
rem скрипты, ai_env, core_paths.py — лежат в подпапке "Tools".
set "TOOLS_DIR=%~dp0Tools\"

if not exist "%TOOLS_DIR%_ensure_env.bat" (
    echo ===================================================
    echo [ОШИБКА] Не найдена папка "Tools" рядом с Launcher.bat,
    echo либо в ней нет файла _ensure_env.bat.
    echo Проверьте, что все файлы перенесены в подпапку "Tools"
    echo рядом с этим Launcher.bat.
    echo ===================================================
    pause
    exit /b 1
)

call "%TOOLS_DIR%_ensure_env.bat"
if errorlevel 1 (
    echo.
    echo [ОШИБКА] Настройка среды не завершилась успешно. Смотрите сообщение выше.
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
echo         ПОРТАТИВНАЯ ИНЖЕНЕРНАЯ ЭКОСИСТЕМА  (версия %VER%)
echo ===================================================
type "%UPD_FILE%" 2>nul
echo   1 - Офисный конвертер (Word/Excel/PPTX/PDF -^> Markdown, без MS Office)
echo   2 - PDF-комбайн с сохранением форматирования (LibreOffice / MS Office)
echo   3 - Расшифровщик видео/аудио (Whisper)
echo   4 - Сборщик контекста для Claude (склейка .md/.txt в Тома)
echo   5 - Анонимизатор персональных данных
echo   6 - Конвертер чертежей AutoCAD (DXF/DWG)
echo   7 - Медиа: скачать (YouTube/VK/TikTok), обрезать, звук, размер кадра, стабилизация
echo   8 - Фото: HEIC-^>JPG, дубликаты, переименование по дате съёмки
echo   9 - Обновить yt-dlp и ffmpeg (если видео не скачиваются или не обрабатываются)
echo   U - Проверить и установить обновление набора
echo   0 - Выход
echo ===================================================
echo.
set /p choice="Выберите пункт: "

if "%choice%"=="1" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%OfficeConverter.py"
if "%choice%"=="2" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%OfficeToPDF.py"
if "%choice%"=="3" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%MediaTranscriber.py"
if "%choice%"=="4" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%ContextMerger.py"
if "%choice%"=="5" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%Anonymizer.py"
if "%choice%"=="6" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%CADtoMD.py"
if "%choice%"=="7" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%Downloader.py"
if "%choice%"=="8" "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%PhotoTools.py"
if "%choice%"=="9" call :update_ytdlp
rem Обновление заменяет и сам Launcher.bat: блок в скобках читается целиком до запуска, после него сразу выход
if /i "%choice%"=="U" ( "%TOOLS_DIR%ai_env\python.exe" "%TOOLS_DIR%Updater.py" update & echo. & pause & exit /b 0 )
if "%choice%"=="0" exit /b 0

echo.
pause
goto menu

:update_ytdlp
echo.
echo Обновляю yt-dlp и ffmpeg до последних версий...
"%TOOLS_DIR%ai_env\python.exe" -m pip install --upgrade yt-dlp imageio-ffmpeg --no-cache-dir
echo.
echo Готово.
exit /b 0

