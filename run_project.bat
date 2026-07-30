@echo off
setlocal enabledelayedexpansion
title PharmaVerify AI - Startup Launcher
color 0B
cls

echo ======================================================================
echo          PharmaVerify AI - System Orchestration Launcher
echo                  Project: Counterfeit Medicine Detection
echo ======================================================================
echo.

:: ==================================================
:: STEP 1: Check Python
:: ==================================================
echo [Step 1/4] Checking Python installation...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo  [ERROR] Python is not found in PATH.
    echo  Install Python 3.11+ from https://www.python.org/downloads/
    echo  and check "Add Python to PATH" during installation.
    echo.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('python --version 2^>^&1') do echo  Found: %%v
echo.

:: ==================================================
:: STEP 2: Check / install Python packages
:: ==================================================
echo [Step 2/4] Verifying Python packages...
python -c "import fastapi, uvicorn, motor, pymongo, jose, passlib, multipart, PIL, numpy, reportlab" >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] All required packages are present.
    goto :check_mongo
)

echo  Some packages are missing. Installing now...
echo fastapi> "%TEMP%\pharma_reqs.txt"
echo uvicorn>> "%TEMP%\pharma_reqs.txt"
echo motor>> "%TEMP%\pharma_reqs.txt"
echo pymongo>> "%TEMP%\pharma_reqs.txt"
echo python-multipart>> "%TEMP%\pharma_reqs.txt"
echo pillow>> "%TEMP%\pharma_reqs.txt"
echo numpy>> "%TEMP%\pharma_reqs.txt"
echo reportlab>> "%TEMP%\pharma_reqs.txt"
python -m pip install --quiet --no-warn-script-location -r "%TEMP%\pharma_reqs.txt"
python -m pip install --quiet --no-warn-script-location "python-jose[cryptography]" "passlib[bcrypt]"
echo  [OK] Installation complete.

:: ==================================================
:: STEP 3: Check / Start MongoDB
:: ==================================================
:check_mongo
echo.
echo [Step 3/4] Checking MongoDB on port 27017...
python -c "import pymongo; pymongo.MongoClient('mongodb://localhost:27017',serverSelectionTimeoutMS=2000).server_info()" >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] MongoDB is already running.
    goto :start_server
)

echo  MongoDB is not responding. Searching for mongod.exe...
set "MONGOD_PATH="

if exist "C:\Program Files\MongoDB\Server\8.0\bin\mongod.exe" set "MONGOD_PATH=C:\Program Files\MongoDB\Server\8.0\bin\mongod.exe"
if exist "C:\Program Files\MongoDB\Server\7.0\bin\mongod.exe" set "MONGOD_PATH=C:\Program Files\MongoDB\Server\7.0\bin\mongod.exe"
if exist "C:\Program Files\MongoDB\Server\6.0\bin\mongod.exe" set "MONGOD_PATH=C:\Program Files\MongoDB\Server\6.0\bin\mongod.exe"
if exist "C:\Program Files\MongoDB\Server\5.0\bin\mongod.exe" set "MONGOD_PATH=C:\Program Files\MongoDB\Server\5.0\bin\mongod.exe"
if exist "C:\MongoDB\bin\mongod.exe"                          set "MONGOD_PATH=C:\MongoDB\bin\mongod.exe"

if not "!MONGOD_PATH!"=="" goto :found_mongod

:: MongoDB not installed
echo.
echo ======================================================================
echo  [NOTICE] MongoDB is NOT installed on this machine.
echo ======================================================================
echo.
echo  MongoDB is required for user accounts, scan history, and audit logs.
echo.
echo  HOW TO INSTALL (free, one-time setup):
echo.
echo  Option A - Using winget (Windows 10/11 built-in):
echo    Open CMD or PowerShell as Administrator and run:
echo      winget install MongoDB.Server
echo.
echo  Option B - Manual download:
echo    1. Visit:  https://www.mongodb.com/try/download/community
echo    2. Select: Windows / .msi / Latest version
echo    3. Run the installer, choose Complete setup
echo    4. Tick   "Install MongoDB as a Windows Service"
echo    5. Click  Install then Finish
echo.
echo  After installing, run this batch file again.
echo ======================================================================
echo.
set /p openlink="Open the MongoDB download page in your browser now? (Y/N): "
if /i "%openlink%"=="Y" start https://www.mongodb.com/try/download/community
echo.
pause
exit /b 1

:found_mongod
echo  Found: !MONGOD_PATH!
if not exist "%~dp0data\db" (
    mkdir "%~dp0data\db"
    echo  Created data folder at: %~dp0data\db
)
echo  Starting MongoDB in a new window...
start "MongoDB Server" cmd /k ""!MONGOD_PATH!" --dbpath "%~dp0data\db" --port 27017"
echo  Waiting for MongoDB to be ready...
set /a att=0
:wait_mongo
timeout /t 2 /nobreak >nul
python -c "import pymongo; pymongo.MongoClient('mongodb://localhost:27017',serverSelectionTimeoutMS=1500).server_info()" >nul 2>&1
if %errorlevel% equ 0 goto :mongo_ready
set /a att+=1
if %att% lss 6 goto :wait_mongo
echo  [WARNING] MongoDB did not respond in 12 s. App may have connection issues.
goto :start_server

:mongo_ready
echo  [OK] MongoDB is ready.

:: ==================================================
:: STEP 4: Launch FastAPI + open browser
:: ==================================================
:start_server
echo.
echo [Step 4/4] Starting PharmaVerify AI backend server...
echo.
echo ======================================================================
echo   Application URL :  http://localhost:8000
echo   API Docs        :  http://localhost:8000/docs
echo   Database        :  MongoDB @ localhost:27017
echo ======================================================================
echo.
echo  Browser will open automatically in 3 seconds.
echo  Press Ctrl+C to stop the server.
echo.

start "" cmd /c "timeout /t 3 /nobreak >nul && start http://localhost:8000"
cd /d "%~dp0aathu_prj"
python -m uvicorn main:app --reload --port 8000 --host 0.0.0.0

echo.
echo  [INFO] Server has stopped.
cd /d "%~dp0"
pause
