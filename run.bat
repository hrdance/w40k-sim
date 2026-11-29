@echo off
rem Starts the backend and frontend in their own windows, then opens the app.
rem Close those two windows (or press Ctrl+C in them) to stop the app.
rem Usage: double-click it, or run "run.bat" (add --no-browser to skip the browser).

setlocal
rem %~dp0 is the folder this .bat file is in, so it works from anywhere.
set ROOT=%~dp0

where uv >nul 2>nul || (
    echo uv was not found. Install it with: winget install astral-sh.uv
    echo Then open a new terminal and try again.
    pause
    exit /b 1
)
where npm >nul 2>nul || (
    echo npm was not found. Install Node.js from https://nodejs.org
    pause
    exit /b 1
)

echo Installing backend packages...
pushd "%ROOT%backend"
call uv sync --quiet || (popd & pause & exit /b 1)
popd

if not exist "%ROOT%frontend\node_modules" (
    echo Installing frontend packages...
    pushd "%ROOT%frontend"
    call npm install || (popd & pause & exit /b 1)
    popd
)

rem "cmd /k" keeps each window open afterwards, so you can read any errors.
start "w40k-sim API" /d "%ROOT%backend" cmd /k uv run uvicorn w40k.api.main:app --reload
start "w40k-sim web" /d "%ROOT%frontend" cmd /k npm run dev

rem Pass --no-browser to skip opening the browser.
if /i not "%~1"=="--no-browser" (
    echo Waiting for the servers to start...
    timeout /t 5 /nobreak >nul
    start "" http://localhost:5173
)

echo.
echo The app is running at http://localhost:5173
echo API docs are at http://localhost:8000/docs
endlocal
