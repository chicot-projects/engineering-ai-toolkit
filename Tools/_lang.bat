@echo off
rem Sets EAIT_LANG (ru en de es it fr zh) and loads the launcher texts _lang_<code>.bat.
rem Order: EAIT_LANG already set -> Tools\lang.txt (menu item L) -> Windows display language -> en.
if not defined EAIT_LANG if exist "%~dp0lang.txt" set /p EAIT_LANG=<"%~dp0lang.txt"
if not defined EAIT_LANG for /f "usebackq delims=" %%L in (`powershell -NoProfile -Command "(Get-UICulture).TwoLetterISOLanguageName" ^<nul`) do set "EAIT_LANG=%%L"
if not exist "%~dp0_lang_%EAIT_LANG%.bat" set "EAIT_LANG=en"
call "%~dp0_lang_%EAIT_LANG%.bat"
