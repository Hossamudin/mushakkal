@echo off
setlocal
chcp 65001 >nul
title Mushakkal
cd /d "%~dp0"
echo.
echo   Mushakkal  -  by Hossamudin Hassan
echo   Arabic speech to text with tashkeel. Free, private, on this computer.
echo.

rem ---------- uv installs the right Python and packages inside this folder ----------
set "UV="
where uv >nul 2>nul && set "UV=uv"
if not defined UV if exist "%USERPROFILE%\.local\bin\uv.exe" set "UV=%USERPROFILE%\.local\bin\uv.exe"
if defined UV goto device
echo   One free tool is needed: uv, from https://astral.sh
set /p ANS="  Install it now? (Y/N): "
if /i not "%ANS%"=="Y" goto stop
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
set "UV=%USERPROFILE%\.local\bin\uv.exe"
if not exist "%UV%" goto fail

:device
rem check_device.py decides: "cuda" for a suitable NVIDIA card, otherwise "cpu"
set "EXTRA="
"%UV%" run -q --no-project --python 3.12 python check_device.py --extra >"%TEMP%\mushakkal-device.txt" && set /p EXTRA=<"%TEMP%\mushakkal-device.txt"
if not "%EXTRA%"=="cuda" set "EXTRA=cpu"

rem ---------- install only when something changed, so later starts work offline ----------
if not exist ".venv\Scripts\python.exe" goto install
if not exist ".venv\installed-%EXTRA%.lock" goto install
fc /b uv.lock ".venv\installed-%EXTRA%.lock" >nul 2>nul && goto run
:install
if "%EXTRA%"=="cuda" echo   NVIDIA card found. Installing about 3 GB, only once...
if "%EXTRA%"=="cpu" echo   Installing, only once...
rem big downloads drop on slow connections: fewer at once, and try again (finished parts are kept)
set UV_HTTP_TIMEOUT=60
set UV_HTTP_RETRIES=10
set UV_CONCURRENT_DOWNLOADS=4
set TRY=0
:sync
set /a TRY+=1
"%UV%" sync --locked --no-dev --extra %EXTRA% && goto synced
if %TRY% GEQ 4 goto fail
echo   The download was interrupted. Trying again (%TRY% of 3)...
timeout /t 5 /nobreak >nul 2>nul
goto sync
:synced
del /q ".venv\installed-*.lock" >nul 2>nul
copy /y uv.lock ".venv\installed-%EXTRA%.lock" >nul

:run
if "%~1"=="--install-only" exit /b 0
".venv\Scripts\python.exe" app\server.py %*
if not errorlevel 1 goto stop

:fail
echo.
echo   Something went wrong. Check your internet connection and free disk space, then try again.
echo   For a diagnosis, run:  uv run --no-project python check_device.py
pause
exit /b 1

:stop
pause
exit /b 0
