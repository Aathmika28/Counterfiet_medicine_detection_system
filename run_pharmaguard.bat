@echo off
setlocal enabledelayedexpansion
title PharmaGuard AI - Full Stack Launcher
color 0B
cls

echo ======================================================================
echo          PharmaGuard AI - Full Stack Launcher
echo   Frontend (React/Vite) + Backend (FastAPI) + Ollama check
echo   Project: Aathu_Project\pharmaguard-ai-main
echo   (For the older aathu_prj prototype, use run_project.bat instead.)
echo ======================================================================
echo.

set "ROOT=%~dp0Aathu_Project\pharmaguard-ai-main"
set "BACKEND=%ROOT%\backend"

if not exist "%ROOT%\package.json" (
    echo  [ERROR] Could not find %ROOT%
    echo  This launcher expects the folder layout from the repo root.
    pause
    exit /b 1
)

:: ==================================================
:: STEP 1: Check Node.js
:: ==================================================
echo [1/6] Checking Node.js...
node --version >nul 2>&1
if %errorlevel% neq 0 (
    echo  [ERROR] Node.js not found in PATH.
    echo  Install Node.js 20+ from https://nodejs.org and try again.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('node --version') do echo  Found: Node %%v
echo.

:: ==================================================
:: STEP 2: Check Python
:: ==================================================
echo [2/6] Checking Python...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo  [ERROR] Python not found in PATH.
    echo  Install Python 3.11+ from https://www.python.org/downloads/
    echo  and check "Add Python to PATH" during installation.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('python --version') do echo  Found: %%v
echo.

:: ==================================================
:: STEP 3: Backend venv + dependencies + .env
:: ==================================================
echo [3/6] Setting up backend...
if not exist "%BACKEND%\.venv" (
    echo  Creating Python virtual environment...
    python -m venv "%BACKEND%\.venv"
)
call "%BACKEND%\.venv\Scripts\activate.bat"

echo  Installing/verifying Python packages (first run can take a few minutes)...
python -m pip install --quiet --disable-pip-version-check -r "%BACKEND%\requirements.txt"

if not exist "%BACKEND%\.env" (
    copy "%BACKEND%\.env.example" "%BACKEND%\.env" >nul
    echo.
    echo  ======================================================================
    echo   [ACTION NEEDED] backend\.env was just created from the template.
    echo  ======================================================================
    echo   Edit it now and set at minimum:
    echo     DATABASE_URL         ^(Supabase Postgres connection string^)
    echo     SUPABASE_JWT_SECRET  ^(Supabase -^> Project Settings -^> API^)
    echo   Optional but recommended:
    echo     OLLAMA_VISION_MODEL  ^(must match a model you've pulled with `ollama pull`^)
    echo.
    echo   Notepad will open the file now. Save and close it, then re-run this
    echo   launcher.
    echo  ======================================================================
    notepad "%BACKEND%\.env"
    pause
    exit /b 1
)
echo  [OK] backend\.env found.
echo.

:: ==================================================
:: STEP 4: Backend preflight (informational)
:: ==================================================
echo [4/6] Running backend preflight checks...
pushd "%BACKEND%"
python scripts\preflight.py
popd
echo.

:: ==================================================
:: STEP 5: Ollama reachability (informational)
:: ==================================================
echo [5/6] Checking Ollama...
curl -s -m 2 http://localhost:11434/api/tags >nul 2>&1
if %errorlevel% neq 0 (
    echo  [WARNING] Ollama is not reachable at http://localhost:11434
    echo  The AI packaging-extraction stage will degrade gracefully without it.
    echo  Install from https://ollama.com, run "ollama serve", then
    echo  "ollama pull llama3.2-vision" ^(or any vision-capable model^).
) else (
    echo  [OK] Ollama is reachable.
)
echo.

:: ==================================================
:: STEP 6: Frontend dependencies + .env
:: ==================================================
echo [6/6] Setting up frontend...
if not exist "%ROOT%\node_modules" (
    echo  Installing npm packages ^(first run can take a few minutes^)...
    pushd "%ROOT%"
    call npm install
    popd
)

if not exist "%ROOT%\.env" (
    copy "%ROOT%\.env.example" "%ROOT%\.env" >nul
    echo.
    echo  ======================================================================
    echo   [ACTION NEEDED] frontend .env was just created from the template.
    echo  ======================================================================
    echo   Edit it now: set VITE_SUPABASE_URL, VITE_SUPABASE_PUBLISHABLE_KEY,
    echo   VITE_SUPABASE_PROJECT_ID, and keep VITE_API_BASE_URL=http://localhost:8000
    echo.
    echo   Notepad will open the file now. Save and close it, then re-run this
    echo   launcher.
    echo  ======================================================================
    notepad "%ROOT%\.env"
    pause
    exit /b 1
)
echo  [OK] frontend .env found.
echo.

:: ==================================================
:: Launch both servers in their own windows
:: ==================================================
echo ======================================================================
echo   Backend  : http://localhost:8000   (API docs at /docs)
echo   Frontend : http://localhost:5173
echo ======================================================================
echo.

start "PharmaGuard Backend (FastAPI)" cmd /k "cd /d "%BACKEND%" && call .venv\Scripts\activate.bat && uvicorn main:app --reload --port 8000"
timeout /t 3 /nobreak >nul
start "PharmaGuard Frontend (Vite)" cmd /k "cd /d "%ROOT%" && npm run dev"

echo  Waiting for the frontend dev server to boot...
timeout /t 6 /nobreak >nul
start http://localhost:5173

echo.
echo  Both servers are running in their own windows.
echo  Close those windows (or Ctrl+C inside them) to stop the app.
echo  This launcher window can be closed now.
echo.
pause
