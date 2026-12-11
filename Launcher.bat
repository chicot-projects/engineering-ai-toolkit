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

:menu
cls
echo ===================================================
echo         ПОРТАТИВНАЯ ИНЖЕНЕРНАЯ ЭКОСИСТЕМА
echo ===================================================
echo   1 - Офисный конвертер (Word/Excel/PPTX/PDF -^> Markdown, без MS Office)
echo   2 - PDF-комбайн с сохранением форматирования (LibreOffice / MS Office)
echo   3 - Расшифровщик видео/аудио (Whisper)
echo   4 - Сборщик контекста для Claude (склейка .md/.txt в Тома)
echo   5 - Анонимизатор персональных данных
echo   6 - Конвертер чертежей AutoCAD (DXF/DWG)
echo   7 - Медиа: скачать (YouTube/VK/TikTok), обрезать, звук, размер кадра, стабилизация
echo   8 - Фото-инструменты (HEIC-^>JPG и поиск дубликатов)
echo   9 - Обновить yt-dlp (если видео перестали скачиваться)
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
if "%choice%"=="0" exit /b 0

echo.
pause
goto menu

:update_ytdlp
echo.
echo Обновляю yt-dlp до последней версии...
"%TOOLS_DIR%ai_env\python.exe" -m pip install --upgrade yt-dlp --no-cache-dir
echo.
echo Готово.
exit /b 0

