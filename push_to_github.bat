@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================
echo   Pushing to GitHub...
echo ========================================
echo.

where gh >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo Installing GitHub CLI...
    winget install GitHub.cli --accept-package-agreements --disable-interactivity >nul 2>nul
)

echo Creating repository "diy-inventory" and pushing...
echo If prompted, log in to GitHub in your browser.
echo.
gh repo create diy-inventory --public --source=. --remote=origin --push

echo.
if %ERRORLEVEL% equ 0 (
    echo Success! Repository: https://github.com/tudou3007/diy-inventory
) else (
    echo Failed. Try running this in a regular PowerShell window:
    echo   cd %~dp0
    echo   gh repo create diy-inventory --public --source=. --remote=origin --push
)
pause
