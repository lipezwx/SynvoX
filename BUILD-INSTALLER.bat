@echo off
setlocal
title Build Synvox installer
cd /d "%~dp0"

echo ==================================================
echo   Synvox Invoice Extractor - one-click installer build
echo ==================================================
echo.

REM ---------- 1. Python 3.12 (3.13+ lacks OCR wheels) ----------
py -3.12 -c "import sys" >nul 2>&1
if errorlevel 1 if not exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    echo [1/3] Installing Python 3.12 with winget...
    winget install --id Python.Python.3.12 -e --silent --accept-package-agreements --accept-source-agreements
)
echo [1/3] Python 3.12 OK

REM ---------- 2. Inno Setup 6 ----------
set "HAVE_ISCC="
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe") do if exist %%P set "HAVE_ISCC=1"
if not defined HAVE_ISCC (
    echo [2/3] Installing Inno Setup 6 with winget...
    winget install --id JRSoftware.InnoSetup -e --silent --accept-package-agreements --accept-source-agreements
)
echo [2/3] Inno Setup OK

REM ---------- 3. Build ----------
echo [3/3] Building (the first run downloads about 500 MB, 5-15 min)...
powershell -NoProfile -ExecutionPolicy Bypass -File "installer\build_installer.ps1" -SkipTests
if errorlevel 1 goto :fail

echo.
echo ==================================================
echo   DONE. Your installer is in installer\Output
echo ==================================================
explorer "installer\Output"
pause
exit /b 0

:fail
echo.
echo Build FAILED. The red ERROR line above says what went wrong.
echo If Python or Inno Setup were just installed, close this window and run it again.
pause
exit /b 1
