@echo off
setlocal
title WorkBridge

set "PROJECT_DIR=%~dp0"
set "BACKEND_DIR=%PROJECT_DIR%backend"
set "FRONTEND_DIR=%PROJECT_DIR%frontend"
set "VENV_PYTHON=%BACKEND_DIR%\venv\Scripts\python.exe"

if not exist "%VENV_PYTHON%" (
	python -m venv "%BACKEND_DIR%\venv"
	if errorlevel 1 goto setup_failed
	"%VENV_PYTHON%" -m pip install -r "%BACKEND_DIR%\requirements.txt"
	if errorlevel 1 goto setup_failed
)

if not exist "%FRONTEND_DIR%\node_modules" (
	pushd "%FRONTEND_DIR%"
	call npm install
	if errorlevel 1 (
		popd
		goto setup_failed
	)
	popd
)

powershell -NoProfile -Command "if (Get-NetTCPConnection -State Listen -LocalPort 5000 -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
if errorlevel 1 (
	pushd "%BACKEND_DIR%"
	start "" /min cmd /c ""%VENV_PYTHON%" app.py"
	popd
)

powershell -NoProfile -Command "if (Get-NetTCPConnection -State Listen -LocalPort 5173 -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
if errorlevel 1 (
	pushd "%FRONTEND_DIR%"
	start "" /min cmd /c "npm run dev -- --host 127.0.0.1"
	popd
)

timeout /t 5 /nobreak >nul
start "" http://localhost:5173
exit

:setup_failed
echo WorkBridge could not prepare its dependencies. Check that Python and Node.js are installed.
pause
exit /b 1