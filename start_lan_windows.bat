@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo Run start_windows.bat first to install dependencies.
    pause
    exit /b 1
)
echo Run ONLY on a trusted private network or isolated hotspot.
echo Do not expose this unauthenticated development server publicly.
echo On your phone, open http://YOUR_LAPTOP_IPV4:8000
ipconfig
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
pause
