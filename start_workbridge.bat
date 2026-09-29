@echo off
title WorkBridge

cd /d "%~dp0backend"

start "" /min cmd /c ".\venv\Scripts\python.exe app.py"

cd /d "%~dp0frontend"

start "" /min cmd /c "npm run dev"

timeout /t 5 /nobreak >nul

start "" msedge --app=http://localhost:5173

exit