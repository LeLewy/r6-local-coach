@echo off
set "REPO_DIR=%~dp0"
if "%REPO_DIR:~-1%"=="\" set "REPO_DIR=%REPO_DIR:~0,-1%"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%REPO_DIR%\update.ps1" -RepoRoot "%REPO_DIR%"
if errorlevel 1 (
    echo.
    echo Update fehlgeschlagen. Bitte Meldung oben pruefen.
    pause
)
